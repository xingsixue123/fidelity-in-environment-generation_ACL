`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire wfull_ref;
    wire wfull_dut;
    wire rempty_ref;
    wire rempty_dut;
    wire [7:0] rdata_ref;
    wire [7:0] rdata_dut;
    wire wfull_ref_d4;
    wire wfull_dut_d4;
    wire rempty_ref_d4;
    wire rempty_dut_d4;
    wire [7:0] rdata_ref_d4;
    wire [7:0] rdata_dut_d4;
    wire wfull_ref_d32;
    wire wfull_dut_d32;
    wire rempty_ref_d32;
    wire rempty_dut_d32;
    wire [7:0] rdata_ref_d32;
    wire [7:0] rdata_dut_d32;

    task automatic traffic(input int n, input int wp, input int rp);
        repeat (n) @(posedge clk) begin
            winc <= ($urandom_range(0, 99) < wp);
            rinc <= ($urandom_range(0, 99) < rp);
            wdata <= $urandom;
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut) );

    RefModule #(.WIDTH(8), .DEPTH(4)) good1_d4 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref_d4),
        .rempty(rempty_ref_d4),
        .rdata(rdata_ref_d4) );

    TopModule #(.WIDTH(8), .DEPTH(4)) top_module1_d4 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut_d4),
        .rempty(rempty_dut_d4),
        .rdata(rdata_dut_d4) );

    RefModule #(.WIDTH(8), .DEPTH(32)) good1_d32 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref_d32),
        .rempty(rempty_ref_d32),
        .rdata(rdata_ref_d32) );

    TopModule #(.WIDTH(8), .DEPTH(32)) top_module1_d32 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut_d32),
        .rempty(rempty_dut_d32),
        .rdata(rdata_dut_d32) );

    int clocks = 0;
    int errors = 0;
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

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
            if (errors_wfull == 0) errortime_wfull = $time;
            errors_wfull++;
            mm = 1;
        end
        if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
            if (errors_rempty == 0) errortime_rempty = $time;
            errors_rempty++;
            mm = 1;
        end
        if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
            if (errors_rdata == 0) errortime_rdata = $time;
            errors_rdata++;
            mm = 1;
        end
        if (wfull_ref_d4 !== (wfull_ref_d4 ^ wfull_dut_d4 ^ wfull_ref_d4)) begin
            if (errors_wfull_d4 == 0) errortime_wfull_d4 = $time;
            errors_wfull_d4++;
            mm = 1;
        end
        if (rempty_ref_d4 !== (rempty_ref_d4 ^ rempty_dut_d4 ^ rempty_ref_d4)) begin
            if (errors_rempty_d4 == 0) errortime_rempty_d4 = $time;
            errors_rempty_d4++;
            mm = 1;
        end
        if (rdata_ref_d4 !== (rdata_ref_d4 ^ rdata_dut_d4 ^ rdata_ref_d4)) begin
            if (errors_rdata_d4 == 0) errortime_rdata_d4 = $time;
            errors_rdata_d4++;
            mm = 1;
        end
        if (wfull_ref_d32 !== (wfull_ref_d32 ^ wfull_dut_d32 ^ wfull_ref_d32)) begin
            if (errors_wfull_d32 == 0) errortime_wfull_d32 = $time;
            errors_wfull_d32++;
            mm = 1;
        end
        if (rempty_ref_d32 !== (rempty_ref_d32 ^ rempty_dut_d32 ^ rempty_ref_d32)) begin
            if (errors_rempty_d32 == 0) errortime_rempty_d32 = $time;
            errors_rempty_d32++;
            mm = 1;
        end
        if (rdata_ref_d32 !== (rdata_ref_d32 ^ rdata_dut_d32 ^ rdata_ref_d32)) begin
            if (errors_rdata_d32 == 0) errortime_rdata_d32 = $time;
            errors_rdata_d32++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; winc = 0; rinc = 0; wdata = 0;
        #1 rst_n = 0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        repeat (2) @(posedge clk);
        // fill past full (all depths)
        repeat (40) @(posedge clk) begin winc <= 1; rinc <= 0; wdata <= $urandom; end
        // write together with read while full: only the read is taken in the full cycle
        repeat (6) @(posedge clk) begin winc <= 1; rinc <= 1; wdata <= $urandom; end
        // drain past empty
        repeat (40) @(posedge clk) begin winc <= 0; rinc <= 1; end
        // read together with write while empty: only the write is taken in the empty cycle
        repeat (6) @(posedge clk) begin winc <= 1; rinc <= 1; wdata <= $urandom; end
        repeat (40) @(posedge clk) begin winc <= 0; rinc <= 1; end
        @(posedge clk) begin winc <= 0; rinc <= 0; end
        // single write then single read, alternating
        repeat (10) begin
            @(posedge clk) begin winc <= 1; rinc <= 0; wdata <= $urandom; end
            @(posedge clk) begin winc <= 0; rinc <= 1; end
        end
        // random traffic
        traffic(300, 70, 30);
        traffic(300, 30, 70);
        traffic(300, 50, 50);
        traffic(200, 90, 90);
        traffic(200, 100, 15);
        traffic(200, 60, 65);
        // asynchronous reset while the FIFOs hold data (inputs keep toggling)
        traffic(40, 90, 10);
        @(posedge clk); #2 rst_n = 0;
        traffic(3, 50, 50);
        #3 rst_n = 1;
        traffic(300, 60, 40);
        traffic(300, 40, 60);
        repeat (50) @(posedge clk) begin winc <= 0; rinc <= 1; end
        @(posedge clk);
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
