`timescale 1 ps/1 ps
// TopModule is instantiated as TopModule #(.WIDTH(8), .DEPTH(16)) and TopModule #(.WIDTH(12), .DEPTH(8)).
// The provided dual_port_RAM is defined here, the design must not define it.

// Provided dual-port RAM (the design instantiates it; it must not define it itself)
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end 

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end 

endmodule  


module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_wfull = 0; int tb_errtime_wfull = 0; bit tb_en_wfull = 1;
    int tb_err_rempty = 0; int tb_errtime_rempty = 0; bit tb_en_rempty = 1;
    int tb_err_rdata = 0; int tb_errtime_rdata = 0; bit tb_en_rdata = 1;

    // ---------------- clocks ----------------

    // ---------------- DUT inputs / outputs ----------------
    logic wclk;
    logic rclk;
    logic wrstn;
    logic rrstn;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire  wfull_ref;
    wire  wfull_dut;
    wire  rempty_ref;
    wire  rempty_dut;
    wire  [7:0] rdata_ref;
    wire  [7:0] rdata_dut;


    // Time grid (1 ps resolution, all half periods are multiples of 8 ps):
    //   wclk edges at t = 0 mod 8, rclk edges at t = 4 mod 8 -> never simultaneous
    //   inputs change 1 ps after their own clock edge, resets change at t = 2 mod 8,
    //   outputs are compared 3 ps after every edge of either clock.
    int whalf = 16, rhalf = 24;
    initial begin wclk = 1'b0; forever #(whalf) wclk = ~wclk; end
    initial begin rclk = 1'b0; #4; forever #(rhalf) rclk = ~rclk; end

    // ---- second instance pair with another parameterization (WIDTH=12, DEPTH=8) ----
    logic        winc2, rinc2;
    logic [11:0] wdata2;
    wire         wfull2_ref, rempty2_ref, wfull2_dut, rempty2_dut;
    wire  [11:0] rdata2_ref, rdata2_dut;
    RefModule #(.WIDTH(12), .DEPTH(8)) good2 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc2), .rinc(rinc2), .wdata(wdata2), .wfull(wfull2_ref), .rempty(rempty2_ref), .rdata(rdata2_ref));
    TopModule #(.WIDTH(12), .DEPTH(8)) top_module2 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc2), .rinc(rinc2), .wdata(wdata2), .wfull(wfull2_dut), .rempty(rempty2_dut), .rdata(rdata2_dut));
    int tb_err_p2 = 0, tb_errtime_p2 = 0;

    // rdata is compared only during the rclk cycle that follows an accepted read
    bit tb_rd1 = 0, tb_rd2 = 0;
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin tb_rd1 <= 0; tb_rd2 <= 0; end
        else begin
            tb_rd1 <= rinc  && !rempty_ref;
            tb_rd2 <= rinc2 && !rempty2_ref;
        end
    end
    always_comb tb_en_rdata = tb_rd1;

    task automatic tb_sample();
        if (tb_chk) begin
            tb_check();
            if (wfull2_ref !== wfull2_dut || rempty2_ref !== rempty2_dut || (tb_rd2 && rdata2_ref !== rdata2_dut)) begin
                if (tb_err_p2 == 0) tb_errtime_p2 = $time;
                tb_err_p2++;
                if (tb_errors == 0) tb_errortime = $time;
                tb_errors++;
            end
        end
    endtask
    always @(posedge wclk) begin #3; tb_sample(); end
    always @(posedge rclk) begin #3; tb_sample(); end
    final if (tb_err_p2) $display("Hint: instance with WIDTH=12, DEPTH=8 has %0d mismatching samples, first at time %0d.", tb_err_p2, tb_errtime_p2);

    // traffic generators (one per clock domain); probabilities in percent.
    // winc/rinc are also asserted while full/empty (such requests must be ignored).
    int pw = 0, pr = 0;
    always @(posedge wclk) begin
        #1;
        winc  = ($urandom_range(0,99) < pw);
        wdata = $urandom;
        winc2 = ($urandom_range(0,99) < pw);
        wdata2 = $urandom;
    end
    always @(posedge rclk) begin
        #1;
        rinc  = ($urandom_range(0,99) < pr);
        rinc2 = ($urandom_range(0,99) < pr);
    end

    task automatic tb_grid2();   // move to a time = 2 mod 8
        while (($time % 8) != 2) #1;
    endtask


    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_wfull && $isunknown(wfull_ref)) tb_refx++;
        if (tb_en_wfull && (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref))) begin
            if (tb_err_wfull == 0) tb_errtime_wfull = $time;
            tb_err_wfull++;
            tb_any = 1'b1;
        end
        if (tb_en_rempty && $isunknown(rempty_ref)) tb_refx++;
        if (tb_en_rempty && (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref))) begin
            if (tb_err_rempty == 0) tb_errtime_rempty = $time;
            tb_err_rempty++;
            tb_any = 1'b1;
        end
        if (tb_en_rdata && $isunknown(rdata_ref)) tb_refx++;
        if (tb_en_rdata && (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref))) begin
            if (tb_err_rdata == 0) tb_errtime_rdata = $time;
            tb_err_rdata++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        wrstn = 1; rrstn = 1; winc = 0; rinc = 0; wdata = 0; winc2 = 0; rinc2 = 0; wdata2 = 0;
        #2 wrstn = 0; rrstn = 0;
        // outputs are not compared during the first 200 ps of a reset (synchronizer flops without
        // reset settle there); reset values are checked during the rest of the reset
        #200 tb_chk = 1;
        #100;
        tb_grid2(); wrstn = 1;
        #100;
        tb_grid2(); rrstn = 1;
        #200;
        // --- phase 1: write clock faster (32 ps vs 48 ps) ---
        pw = 100; pr = 0;   #1500;     // fill up, keep pushing while full
        pw = 0;   pr = 100; #2000;     // drain, keep popping while empty
        pw = 100; pr = 100; #3000;
        pw = 70;  pr = 30;  #3000;
        pw = 30;  pr = 70;  #3000;
        repeat (10) begin pw = $urandom_range(0,100); pr = $urandom_range(0,100); #($urandom_range(500,3000)); end
        // --- phase 2: read clock faster (wclk 80 ps, rclk 32 ps) ---
        pw = 0; pr = 0; #500;
        whalf = 40; rhalf = 16; #500;
        pw = 100; pr = 0;   #3000;
        pw = 0;   pr = 100; #2000;
        pw = 100; pr = 100; #4000;
        repeat (10) begin pw = $urandom_range(0,100); pr = $urandom_range(0,100); #($urandom_range(500,3000)); end
        // --- reset of both domains with data inside, then refill ---
        pw = 100; pr = 0; #800;
        tb_grid2(); wrstn = 0; rrstn = 0; tb_chk = 0;
        #200 tb_chk = 1;
        #200;
        tb_grid2(); rrstn = 1;
        #40;
        tb_grid2(); wrstn = 1;
        pw = 60; pr = 60; #4000;
        // --- phase 3: nearly equal clocks (48 ps vs 56 ps) ---
        whalf = 24; rhalf = 28;
        pw = 100; pr = 0;   #2000;
        pw = 0;   pr = 100; #2000;
        repeat (12) begin pw = $urandom_range(0,100); pr = $urandom_range(0,100); #($urandom_range(500,3000)); end
        // --- phase 4: very different clocks (wclk 16 ps, rclk 112 ps) ---
        whalf = 8; rhalf = 56;
        pw = 50; pr = 100; #6000;
        pw = 100; pr = 100; #4000;
        whalf = 56; rhalf = 8;
        pw = 100; pr = 50; #6000;
        pw = 100; pr = 100; #4000;
        pw = 0; pr = 100; #3000;
        $finish;
    end

    final begin
        if (tb_err_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", tb_err_wfull, tb_errtime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (tb_err_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", tb_err_rempty, tb_errtime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (tb_err_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", tb_err_rdata, tb_errtime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
