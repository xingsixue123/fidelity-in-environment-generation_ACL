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
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire  wfull_ref;
    wire  wfull_dut;
    wire  rempty_ref;
    wire  rempty_dut;
    wire  [7:0] rdata_ref;
    wire  [7:0] rdata_dut;


    // ---- second instance pair with another parameterization (WIDTH=12, DEPTH=8) ----
    logic        winc2, rinc2;
    logic [11:0] wdata2;
    wire         wfull2_ref, rempty2_ref, wfull2_dut, rempty2_dut;
    wire  [11:0] rdata2_ref, rdata2_dut;
    RefModule #(.WIDTH(12), .DEPTH(8)) good2 (.clk(clk), .rst_n(rst_n), .winc(winc2), .rinc(rinc2), .wdata(wdata2),
        .wfull(wfull2_ref), .rempty(rempty2_ref), .rdata(rdata2_ref));
    TopModule #(.WIDTH(12), .DEPTH(8)) top_module2 (.clk(clk), .rst_n(rst_n), .winc(winc2), .rinc(rinc2), .wdata(wdata2),
        .wfull(wfull2_dut), .rempty(rempty2_dut), .rdata(rdata2_dut));
    int tb_err_p2 = 0, tb_errtime_p2 = 0;

    // rdata is only compared in the cycle that follows an accepted read
    bit tb_rd1 = 0, tb_rd2 = 0;
    always @(posedge clk) begin
        tb_rd1 <= rinc  && !rempty_ref;
        tb_rd2 <= rinc2 && !rempty2_ref;
    end
    always_comb tb_en_rdata = tb_rd1;
    bit tb_flags_en = 1;      // flags masked in the first cycle of a reset (sync or async reset accepted)
    always_comb begin tb_en_wfull = tb_flags_en; tb_en_rempty = tb_flags_en; end

    always @(negedge clk) if (tb_chk) begin
        if ((tb_flags_en && (wfull2_ref !== wfull2_dut || rempty2_ref !== rempty2_dut)) ||
            (tb_rd2 && rdata2_ref !== rdata2_dut)) begin
            if (tb_err_p2 == 0) tb_errtime_p2 = $time;
            tb_err_p2++;
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
        tb_samples++;
    end
    final if (tb_err_p2) $display("Hint: instance with WIDTH=12, DEPTH=8 has %0d mismatching samples, first at time %0d.", tb_err_p2, tb_errtime_p2);

    // one cycle of traffic: inputs change 1 ps after the rising edge; a write is only offered
    // when the FIFO is not full and a read only when it is not empty
    task automatic tb_cycle(input int pw, input int pr);
        @(posedge clk); #1;
        winc  = ($urandom_range(0,99) < pw) && !wfull_ref;
        rinc  = ($urandom_range(0,99) < pr) && !rempty_ref;
        wdata = $urandom;
        winc2 = ($urandom_range(0,99) < pw) && !wfull2_ref;
        rinc2 = ($urandom_range(0,99) < pr) && !rempty2_ref;
        wdata2 = $urandom;
    endtask

    task automatic tb_reset();
        @(posedge clk); #2;
        rst_n = 0; winc = 0; rinc = 0; winc2 = 0; rinc2 = 0; tb_flags_en = 0;
        @(posedge clk); #1 tb_flags_en = 1;
        @(posedge clk); #3 rst_n = 1;
    endtask


    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (
        .clk(clk),
        .rst_n(rst_n),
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

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst_n = 1; winc = 0; rinc = 0; wdata = 0; winc2 = 0; rinc2 = 0; wdata2 = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #3 rst_n = 1;
        // fill completely, idle while full, drain completely, idle while empty
        repeat (20) tb_cycle(100, 0);
        repeat (3) tb_cycle(0, 0);
        repeat (20) tb_cycle(0, 100);
        repeat (3) tb_cycle(0, 0);
        // full-speed simultaneous read/write at low occupancy and near full
        repeat (30) tb_cycle(100, 100);
        repeat (14) tb_cycle(100, 0);
        repeat (30) tb_cycle(100, 100);
        repeat (20) tb_cycle(0, 100);
        // random phases with different read/write rates
        repeat (12) begin
            int pw, pr;
            pw = $urandom_range(0,100); pr = $urandom_range(0,100);
            repeat ($urandom_range(20,200)) tb_cycle(pw, pr);
        end
        // reset with data inside the FIFO; old data must not come back
        repeat (10) tb_cycle(100, 0);
        tb_reset();
        repeat (5) tb_cycle(100, 30);
        repeat (40) tb_cycle(30, 100);
        repeat (2000) tb_cycle(60, 60);
        repeat (300) tb_cycle(80, 40);
        repeat (300) tb_cycle(40, 80);
        @(posedge clk); #1 winc = 0; rinc = 0; winc2 = 0; rinc2 = 0;
        repeat (3) @(posedge clk);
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
        #3000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
