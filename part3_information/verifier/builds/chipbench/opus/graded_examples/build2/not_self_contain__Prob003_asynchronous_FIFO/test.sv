`timescale 1 ps/1 ps

// Asynchronous FIFO, default parameters (WIDTH=8, DEPTH=16).
// Two independent clocks whose periods are changed between test phases (write
// faster, read faster, equal, very different ratios). winc/wdata change right
// after posedge wclk, rinc right after posedge rclk. wfull is sampled at every
// negedge wclk and 1 unit before every posedge wclk, rempty and rdata likewise in the
// rclk domain (race free).
// Resets (both domains together) are asserted and released at times that do not
// coincide with clock edges; outputs are also sampled while in reset.
module tb();

    reg wclk = 0, rclk = 0;
    int whalf = 5, rhalf = 7;
    initial forever #(whalf) wclk = ~wclk;
    initial forever #(rhalf) rclk = ~rclk;

    logic       wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;

    wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    RefModule good1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule top_module1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    int errors = 0, errortime = 0, samples = 0;
    int e_wfull = 0, t_wfull = 0, e_rempty = 0, t_rempty = 0, e_rdata = 0, t_rdata = 0;

    // sampled at every negedge wclk and 1 time unit before every posedge wclk
    event wclk_smp;
    always @(negedge wclk) begin -> wclk_smp; #(whalf - 1) -> wclk_smp; end
    always @(wclk_smp) begin
        samples++;
        if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
            if (errors == 0) errortime = $time;
            if (e_wfull == 0) t_wfull = $time;
            errors++; e_wfull++;
        end
    end

    // sampled at every negedge rclk and 1 time unit before every posedge rclk
    event rclk_smp;
    always @(negedge rclk) begin -> rclk_smp; #(rhalf - 1) -> rclk_smp; end
    always @(rclk_smp) begin
        samples++;
        if ({rempty_ref, rdata_ref} !== ({rempty_ref, rdata_ref} ^ {rempty_dut, rdata_dut} ^ {rempty_ref, rdata_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
            if (e_rempty == 0) t_rempty = $time;
            e_rempty++;
        end
        if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
            if (e_rdata == 0) t_rdata = $time;
            e_rdata++;
        end
    end

    // write-side and read-side traffic generators
    task automatic wtraffic(input int n, input int pw);
        repeat (n) @(posedge wclk) begin
            winc  <= ($urandom_range(0, 99) < pw);
            wdata <= $urandom;
        end
        @(posedge wclk) winc <= 1'b0;
    endtask

    task automatic rtraffic(input int n, input int pr);
        repeat (n) @(posedge rclk) rinc <= ($urandom_range(0, 99) < pr);
        @(posedge rclk) rinc <= 1'b0;
    endtask

    time rclk_edge_time = 0, wclk_edge_time = 0;
    always @(rclk) rclk_edge_time = $time;
    always @(wclk) wclk_edge_time = $time;

    // wait until shortly after a negedge wclk, at a time that coincides with no edge
    // of either clock (so that asynchronous reset changes never race a clock edge)
    task automatic wait_quiet();
        bit ok;
        ok = 0;
        @(negedge wclk);
        while (!ok) begin
            #1;
            ok = ((($time - rclk_edge_time) % rhalf) != 0) && ((($time - wclk_edge_time) % whalf) != 0);
        end
    endtask

    // both resets asserted asynchronously, held while the clock periods are changed,
    // then released asynchronously
    task automatic reset_both(input int wh, input int rh);
        wait_quiet();
        wrstn = 0; rrstn = 0;
        winc = 0; rinc = 0;
        #(6 * (whalf + rhalf));
        whalf = wh; rhalf = rh;
        #(6 * (wh + rh) + 1);
        wait_quiet();
        wrstn = 1; rrstn = 1;
    endtask

    // one test phase with given clock half periods
    task automatic phase(input int wh, input int rh);
        reset_both(wh, rh);
        // read from empty, single entries
        fork
            wtraffic(4, 0);
            rtraffic(4, 100);
        join
        fork
            wtraffic(1, 100);
            rtraffic(12, 0);
        join
        fork
            wtraffic(8, 0);
            rtraffic(3, 100);
        join
        // write/read one entry at a time with pauses (flag crossing latency)
        repeat (6) begin
            fork
                wtraffic(1, 100);
                rtraffic(8, 0);
            join
            fork
                wtraffic(8, 0);
                rtraffic(2, 100);
            join
        end
        // fill completely (and keep writing), then drain completely (and keep reading)
        fork
            wtraffic(30, 100);
            rtraffic(4, 0);
        join
        fork
            wtraffic(4, 100);
            rtraffic(30, 100);
        join
        // fill, free one entry at a time from the read side while writing continuously
        fork
            wtraffic(25, 100);
            rtraffic(2, 0);
        join
        fork
            wtraffic(60, 100);
            rtraffic(60, 30);
        join
        fork
            wtraffic(60, 100);
            rtraffic(60, 100);
        join
        // random mixes
        fork
            wtraffic(150, 70);
            rtraffic(150, 40);
        join
        fork
            wtraffic(150, 30);
            rtraffic(150, 80);
        join
        fork
            wtraffic(200, 50);
            rtraffic(200, 50);
        join
        // leave the FIFO partly filled with traffic running before the next reset
        fork
            wtraffic(40, 90);
            rtraffic(10, 20);
        join
    endtask

    initial begin
        wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
        #33 wrstn = 1; rrstn = 1;
        phase(5, 7);      // write clock faster
        phase(5, 3);      // read clock faster
        phase(5, 5);      // same frequency
        phase(5, 23);     // read much slower
        phase(17, 5);     // write much slower
        phase(5, 11);
        phase(6, 6);
        phase(9, 4);
        phase(4, 13);
        // a reset pulse with no clock edge inside, then a short run
        fork
            wtraffic(30, 100);
            rtraffic(3, 0);
        join
        wait_quiet(); wrstn = 0; rrstn = 0;
        #1;
        while (((($time - rclk_edge_time) % rhalf) == 0) || ((($time - wclk_edge_time) % whalf) == 0)) #1;
        wrstn = 1; rrstn = 1;
        fork
            wtraffic(40, 60);
            rtraffic(40, 60);
        join
        repeat (4) @(posedge rclk);
        repeat (4) @(posedge wclk);
        #1 $finish;
    end

    final begin
        if (e_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", e_wfull, t_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (e_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", e_rempty, t_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (e_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", e_rdata, t_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
