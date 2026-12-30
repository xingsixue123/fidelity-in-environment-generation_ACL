`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_wfull = 0;
    int errortime_wfull = 0;
    int errors_rempty = 0;
    int errortime_rempty = 0;
    int errors_rdata = 0;
    int errortime_rdata = 0;

    // wclk edges always fall on even times, rclk edges on odd times: the clocks never coincide.
    int hw = 10;                 // wclk half period (even)
    int hr = 14;                 // rclk half period (even)
    reg wclk = 0;
    reg rclk = 0;
    initial forever begin #(hw) wclk = ~wclk; end
    initial begin #1; forever begin #(hr) rclk = ~rclk; end end

    logic       wrstn, rrstn;
    logic       winc, rinc;
    logic [7:0] wdata;
    logic       wfull_ref, wfull_dut;
    logic       rempty_ref, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    RefModule good1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );

    TopModule top_module1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    wire m_wfull  = (wfull_ref  === (wfull_ref  ^ wfull_dut  ^ wfull_ref));
    wire m_rempty = (rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref));
    wire m_rdata  = (rdata_ref  === (rdata_ref  ^ rdata_dut  ^ rdata_ref));
    wire tb_match = m_wfull && m_rempty && m_rdata;

    // sample at every edge of both clocks
    always @(posedge wclk, negedge wclk, posedge rclk, negedge rclk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!m_wfull) begin
            if (errors_wfull == 0) errortime_wfull = $time;
            errors_wfull++;
        end
        if (!m_rempty) begin
            if (errors_rempty == 0) errortime_rempty = $time;
            errors_rempty++;
        end
        if (!m_rdata) begin
            if (errors_rdata == 0) errortime_rdata = $time;
            errors_rdata++;
        end
    end

    // traffic control: probability (percent) of winc / rinc per own-clock cycle
    int  pw = 0, pr = 0;
    bit  hold = 1;               // forces winc = rinc = 0 (around resets)
    bit  done = 0;

    initial begin                // write domain: changes right after wclk rising edges
        winc <= 1'b0; wdata <= 8'h00;
        while (!done) @(posedge wclk) begin
            winc  <= !hold && (($urandom % 100) < pw);
            wdata <= $urandom;
        end
    end

    initial begin                // read domain: changes right after rclk rising edges
        rinc <= 1'b0;
        while (!done) @(posedge rclk) rinc <= !hold && (($urandom % 100) < pr);
    end

    task automatic phase(input int w_ps, input int pw_i, input int pr_i);
        pw = pw_i; pr = pr_i;
        #(w_ps);
    endtask

    initial begin
        wrstn <= 1'b0; rrstn <= 1'b0;
        repeat (3) @(posedge wclk);
        #2 wrstn = 1'b1;
        @(posedge rclk);
        #2 rrstn = 1'b1;
        @(posedge wclk); @(posedge rclk);
        hold = 0;

        // write clock faster than read clock
        phase(700, 100, 0);          // fill past full
        phase(1200, 0, 100);         // drain past empty
        phase(500, 100, 0);
        phase(600, 100, 100);        // write and read while (nearly) full
        phase(1500, 0, 100);
        phase(300, 100, 100);        // write and read starting from empty
        phase(8000, 50, 50);
        phase(6000, 90, 40);
        phase(6000, 30, 90);
        phase(4000, 100, 100);

        // read clock faster than write clock
        hw = 16; hr = 6;
        phase(1500, 100, 0);
        phase(700, 0, 100);
        phase(8000, 60, 30);
        phase(6000, 90, 90);
        phase(6000, 40, 70);

        // reset both domains in the middle of the traffic (FIFO non-empty)
        phase(3000, 80, 20);
        hold = 1;
        @(posedge wclk); @(posedge rclk); @(posedge wclk);
        #2 begin wrstn = 1'b0; rrstn = 1'b0; end
        repeat (3) @(posedge wclk);
        repeat (3) @(posedge rclk);
        @(posedge rclk); #2 rrstn = 1'b1;
        @(posedge wclk); #2 wrstn = 1'b1;
        @(posedge wclk); @(posedge rclk);
        hold = 0;

        // similar clock frequencies
        hw = 8; hr = 8;
        phase(600, 100, 0);
        phase(600, 0, 100);
        phase(8000, 50, 50);
        phase(5000, 85, 60);
        phase(5000, 60, 85);

        // slow write clock, fast read clock and back
        hw = 30; hr = 4;
        phase(3000, 100, 0);
        phase(6000, 70, 100);
        hw = 4; hr = 30;
        phase(3000, 100, 0);
        phase(3000, 0, 100);
        phase(6000, 100, 50);
        phase(6000, 50, 50);

        hold = 1;
        repeat (6) @(posedge rclk);
        repeat (6) @(posedge wclk);
        done = 1;
        #1 $finish;
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
