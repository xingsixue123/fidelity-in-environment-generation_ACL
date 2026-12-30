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
    int errors_wfull_d4 = 0;
    int errortime_wfull_d4 = 0;
    int errors_rempty_d4 = 0;
    int errortime_rempty_d4 = 0;
    int errors_rdata_d4 = 0;
    int errortime_rdata_d4 = 0;
    int errors_wfull_d32 = 0;
    int errortime_wfull_d32 = 0;
    int errors_rempty_d32 = 0;
    int errortime_rempty_d32 = 0;
    int errors_rdata_d32 = 0;
    int errortime_rdata_d32 = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;
    logic rst_n;

    logic winc, rinc;
    logic [7:0] wdata;
    logic wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;
    logic winc_d4, rinc_d4;
    logic [7:0] wdata_d4;
    logic wfull_d4_ref, wfull_d4_dut, rempty_d4_ref, rempty_d4_dut;
    logic [7:0] rdata_d4_ref, rdata_d4_dut;
    logic winc_d32, rinc_d32;
    logic [7:0] wdata_d32;
    logic wfull_d32_ref, wfull_d32_dut, rempty_d32_ref, rempty_d32_dut;
    logic [7:0] rdata_d32_ref, rdata_d32_dut;

    RefModule good1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );
    TopModule top_module1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    RefModule #(.WIDTH(8), .DEPTH(4)) good2 (
        .clk(clk), .rst_n(rst_n), .winc(winc_d4), .rinc(rinc_d4), .wdata(wdata_d4),
        .wfull(wfull_d4_ref), .rempty(rempty_d4_ref), .rdata(rdata_d4_ref) );
    TopModule #(.WIDTH(8), .DEPTH(4)) top_module2 (
        .clk(clk), .rst_n(rst_n), .winc(winc_d4), .rinc(rinc_d4), .wdata(wdata_d4),
        .wfull(wfull_d4_dut), .rempty(rempty_d4_dut), .rdata(rdata_d4_dut) );

    RefModule #(.WIDTH(8), .DEPTH(32)) good3 (
        .clk(clk), .rst_n(rst_n), .winc(winc_d32), .rinc(rinc_d32), .wdata(wdata_d32),
        .wfull(wfull_d32_ref), .rempty(rempty_d32_ref), .rdata(rdata_d32_ref) );
    TopModule #(.WIDTH(8), .DEPTH(32)) top_module3 (
        .clk(clk), .rst_n(rst_n), .winc(winc_d32), .rinc(rinc_d32), .wdata(wdata_d32),
        .wfull(wfull_d32_dut), .rempty(rempty_d32_dut), .rdata(rdata_d32_dut) );

    wire tb_match = (wfull_ref === (wfull_ref ^ wfull_dut ^ wfull_ref)) && (rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref)) && (rdata_ref === (rdata_ref ^ rdata_dut ^ rdata_ref)) && (wfull_d4_ref === (wfull_d4_ref ^ wfull_d4_dut ^ wfull_d4_ref)) && (rempty_d4_ref === (rempty_d4_ref ^ rempty_d4_dut ^ rempty_d4_ref)) && (rdata_d4_ref === (rdata_d4_ref ^ rdata_d4_dut ^ rdata_d4_ref)) && (wfull_d32_ref === (wfull_d32_ref ^ wfull_d32_dut ^ wfull_d32_ref)) && (rempty_d32_ref === (rempty_d32_ref ^ rempty_d32_dut ^ rempty_d32_ref)) && (rdata_d32_ref === (rdata_d32_ref ^ rdata_d32_dut ^ rdata_d32_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(wfull_ref === (wfull_ref ^ wfull_dut ^ wfull_ref))) begin
            if (errors_wfull == 0) errortime_wfull = $time;
            errors_wfull++;
        end
        if (!(rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref))) begin
            if (errors_rempty == 0) errortime_rempty = $time;
            errors_rempty++;
        end
        if (!(rdata_ref === (rdata_ref ^ rdata_dut ^ rdata_ref))) begin
            if (errors_rdata == 0) errortime_rdata = $time;
            errors_rdata++;
        end
        if (!(wfull_d4_ref === (wfull_d4_ref ^ wfull_d4_dut ^ wfull_d4_ref))) begin
            if (errors_wfull_d4 == 0) errortime_wfull_d4 = $time;
            errors_wfull_d4++;
        end
        if (!(rempty_d4_ref === (rempty_d4_ref ^ rempty_d4_dut ^ rempty_d4_ref))) begin
            if (errors_rempty_d4 == 0) errortime_rempty_d4 = $time;
            errors_rempty_d4++;
        end
        if (!(rdata_d4_ref === (rdata_d4_ref ^ rdata_d4_dut ^ rdata_d4_ref))) begin
            if (errors_rdata_d4 == 0) errortime_rdata_d4 = $time;
            errors_rdata_d4++;
        end
        if (!(wfull_d32_ref === (wfull_d32_ref ^ wfull_d32_dut ^ wfull_d32_ref))) begin
            if (errors_wfull_d32 == 0) errortime_wfull_d32 = $time;
            errors_wfull_d32++;
        end
        if (!(rempty_d32_ref === (rempty_d32_ref ^ rempty_d32_dut ^ rempty_d32_ref))) begin
            if (errors_rempty_d32 == 0) errortime_rempty_d32 = $time;
            errors_rempty_d32++;
        end
        if (!(rdata_d32_ref === (rdata_d32_ref ^ rdata_d32_dut ^ rdata_d32_ref))) begin
            if (errors_rdata_d32 == 0) errortime_rdata_d32 = $time;
            errors_rdata_d32++;
        end
    end

    bit in_reset = 1;  // stimulus processes keep winc/rinc low while this is set

    task automatic drive(input bit w, input bit r);
        @(posedge clk) begin
            winc <= w && !in_reset; rinc <= r && !in_reset; wdata <= $urandom;
        end
    endtask
    task automatic phase(input int n, input int pw, input int pr);
        repeat (n) drive(($urandom % 100) < pw, ($urandom % 100) < pr);
    endtask
    task automatic run();
        // fill past full, drain past empty
        repeat (16 + 3) drive(1, 0);
        repeat (16 + 3) drive(0, 1);
        // fill, then write+read while full (write ignored), then drain to empty and write+read while empty
        repeat (16) drive(1, 0);
        repeat (3) drive(1, 1);
        drive(0, 0);
        drive(1, 1);
        repeat (16 + 2) drive(0, 1);
        repeat (3) drive(1, 1);
        repeat (4) drive(0, 1);
        // random traffic with varying bias
        phase(300, 80, 30);
        phase(300, 30, 80);
        phase(300, 50, 50);
        phase(300, 95, 60);
        phase(300, 60, 95);
        phase(200, 100, 100);
        phase(300, 50, 50);
    endtask

    task automatic drive_d4(input bit w, input bit r);
        @(posedge clk) begin
            winc_d4 <= w && !in_reset; rinc_d4 <= r && !in_reset; wdata_d4 <= $urandom;
        end
    endtask
    task automatic phase_d4(input int n, input int pw, input int pr);
        repeat (n) drive_d4(($urandom % 100) < pw, ($urandom % 100) < pr);
    endtask
    task automatic run_d4();
        // fill past full, drain past empty
        repeat (4 + 3) drive_d4(1, 0);
        repeat (4 + 3) drive_d4(0, 1);
        // fill, then write+read while full (write ignored), then drain to empty and write+read while empty
        repeat (4) drive_d4(1, 0);
        repeat (3) drive_d4(1, 1);
        drive_d4(0, 0);
        drive_d4(1, 1);
        repeat (4 + 2) drive_d4(0, 1);
        repeat (3) drive_d4(1, 1);
        repeat (4) drive_d4(0, 1);
        // random traffic with varying bias
        phase_d4(300, 80, 30);
        phase_d4(300, 30, 80);
        phase_d4(300, 50, 50);
        phase_d4(300, 95, 60);
        phase_d4(300, 60, 95);
        phase_d4(200, 100, 100);
        phase_d4(300, 50, 50);
    endtask

    task automatic drive_d32(input bit w, input bit r);
        @(posedge clk) begin
            winc_d32 <= w && !in_reset; rinc_d32 <= r && !in_reset; wdata_d32 <= $urandom;
        end
    endtask
    task automatic phase_d32(input int n, input int pw, input int pr);
        repeat (n) drive_d32(($urandom % 100) < pw, ($urandom % 100) < pr);
    endtask
    task automatic run_d32();
        // fill past full, drain past empty
        repeat (32 + 3) drive_d32(1, 0);
        repeat (32 + 3) drive_d32(0, 1);
        // fill, then write+read while full (write ignored), then drain to empty and write+read while empty
        repeat (32) drive_d32(1, 0);
        repeat (3) drive_d32(1, 1);
        drive_d32(0, 0);
        drive_d32(1, 1);
        repeat (32 + 2) drive_d32(0, 1);
        repeat (3) drive_d32(1, 1);
        repeat (4) drive_d32(0, 1);
        // random traffic with varying bias
        phase_d32(300, 80, 30);
        phase_d32(300, 30, 80);
        phase_d32(300, 50, 50);
        phase_d32(300, 95, 60);
        phase_d32(300, 60, 95);
        phase_d32(200, 100, 100);
        phase_d32(300, 50, 50);
    endtask

    initial begin
        rst_n <= 1'b0;
        winc <= 1'b0; rinc <= 1'b0; wdata <= 8'h00;
        winc_d4 <= 1'b0; rinc_d4 <= 1'b0; wdata_d4 <= 8'h00;
        winc_d32 <= 1'b0; rinc_d32 <= 1'b0; wdata_d32 <= 8'h00;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        in_reset = 0;
        fork
            run();
            run_d4();
            run_d32();
            begin
                // asynchronous reset in the middle of the random traffic
                repeat (1200) @(posedge clk);
                in_reset = 1;
                @(posedge clk); #3 rst_n = 1'b0;
                repeat (3) @(posedge clk);
                #3 rst_n = 1'b1;
                @(posedge clk); in_reset = 0;
            end
        join
        repeat (3) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        if (errors_wfull_d4) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull_d4", errors_wfull_d4, errortime_wfull_d4);
        else $display("Hint: Output '%s' has no mismatches.", "wfull_d4");
        if (errors_rempty_d4) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty_d4", errors_rempty_d4, errortime_rempty_d4);
        else $display("Hint: Output '%s' has no mismatches.", "rempty_d4");
        if (errors_rdata_d4) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata_d4", errors_rdata_d4, errortime_rdata_d4);
        else $display("Hint: Output '%s' has no mismatches.", "rdata_d4");
        if (errors_wfull_d32) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull_d32", errors_wfull_d32, errortime_wfull_d32);
        else $display("Hint: Output '%s' has no mismatches.", "wfull_d32");
        if (errors_rempty_d32) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty_d32", errors_rempty_d32, errortime_rempty_d32);
        else $display("Hint: Output '%s' has no mismatches.", "rempty_d32");
        if (errors_rdata_d32) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata_d32", errors_rdata_d32, errortime_rdata_d32);
        else $display("Hint: Output '%s' has no mismatches.", "rdata_d32");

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
