`timescale 1 ps/1 ps

// Dual-port RAM exactly as given in the prompt ("provided"; the evaluation compiles it
// together with the candidate, which must not define it).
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

// Timing grid: all wclk transitions at t = 0 (mod 8), all rclk transitions at t = 4 (mod 8)
// (half periods are multiples of 8), samples at 1 unit before every transition of either
// clock (t = 3 / 7 mod 8). All asynchronous stimulus (resets, parameter changes) happens at
// t = 2 / 6 (mod 8), i.e. never at a clock edge or a sample point.
module stimulus_gen (
    input  wclk,
    input  rclk,
    output logic       wrstn,
    output logic       rrstn,
    output logic       winc,
    output logic       rinc,
    output logic [7:0] wdata,
    output int         wh,      // wclk half period
    output int         rh       // rclk half period
);
    int pw = 0, pr = 0;          // request probabilities in percent
    bit wjit = 0, rjit = 0;      // random half periods (jitter) enabled

    // synchronous requests: winc/wdata change right after posedge wclk, rinc after posedge rclk
    always @(posedge wclk) begin
        winc  <= ($urandom % 100) < pw;
        wdata <= $urandom;
    end
    always @(posedge rclk) rinc <= ($urandom % 100) < pr;

    always @(wclk) if (wjit) wh = 8 * (1 + $urandom % 5);
    always @(rclk) if (rjit) rh = 8 * (1 + $urandom % 5);

    // wait n posedges of a clock, then 2 more units (a free time slot)
    task automatic wait_w(input int n); repeat (n) @(posedge wclk); #2; endtask
    task automatic wait_r(input int n); repeat (n) @(posedge rclk); #2; endtask

    // both domains reset together (asynchronously, between edges), staggered release
    task automatic reset_both(input bit w_first, input int n);
        wait_w(1);
        wrstn = 1'b0; rrstn = 1'b0;
        if (w_first) begin wait_w(n); wrstn = 1'b1; wait_r(n + 1); rrstn = 1'b1; end
        else         begin wait_r(n); rrstn = 1'b1; wait_w(n + 1); wrstn = 1'b1; end
    endtask

    task automatic scenario();
        pw = 0; pr = 100;
        repeat (3) begin                      // isolated single writes, reader always requesting
            wait_w(1); pw = 100; wait_w(1); pw = 0;
            wait_r(6);
        end
        wait_w(1); pw = 100; wait_w(5); pw = 0; wait_r(14);     // short burst
        pr = 0; wait_w(1); pw = 100; wait_w(24);                 // fill to full + rejected writes
        repeat (3) begin                      // isolated single reads from full, writer always requesting
            wait_r(1); pr = 100; wait_r(1); pr = 0;
            wait_w(8); wait_r(2);
        end
        pw = 0; wait_r(1); pr = 100; wait_r(24);                 // drain to empty + rejected reads
        pw = 100; wait_w(60);                                    // streaming
        pw = 70; pr = 70; wait_w(60);
        pw = 30; pr = 90; wait_r(40);
        pw = 100; pr = 30; wait_w(40);
        reset_both($urandom % 2, 1 + $urandom % 3);              // reset with data in the FIFO
        pw = 60; pr = 60; wait_w(50);
        pw = 0; pr = 100; wait_r(24);
    endtask

    initial begin
        wh = 8; rh = 24;
        wrstn <= 1'b0; rrstn <= 1'b0;
        winc  <= 1'b0; rinc  <= 1'b0; wdata <= 8'h00;

        // write domain leaves reset first and fills the FIFO while the read domain is
        // still in reset; then the read domain is released and drains it
        pw = 100; pr = 100;
        wait_w(3); wrstn = 1'b1;
        wait_w(24); pw = 0;
        wait_r(2); rrstn = 1'b1;
        wait_r(24);
        pr = 0;

        // directed scenarios at several clock ratios (write faster, read faster, equal ...)
        wh = 8;  rh = 24; scenario();
        wh = 24; rh = 8;  scenario();
        wh = 8;  rh = 8;  scenario();
        wh = 16; rh = 40; scenario();
        wh = 40; rh = 16; scenario();
        wh = 8;  rh = 16; scenario();

        // read domain released first after a reset while full
        pr = 0; pw = 100; wait_w(20);
        reset_both(1'b0, 2);
        pw = 0; pr = 100; wait_r(10);

        // random clock periods (both clocks jitter) and random request rates, random resets
        wjit = 1; rjit = 1;
        repeat (25) begin
            pw = $urandom % 101; pr = $urandom % 101;
            if ($urandom % 4 == 0) pw = 100;
            if ($urandom % 4 == 0) pr = 100;
            wait_w(30 + $urandom % 60);
            if ($urandom % 3 == 0) reset_both($urandom % 2, 1 + $urandom % 3);
        end
        wjit = 0; rjit = 0;
        pw = 0; pr = 100; wait_r(30);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_wfull;
        int errortime_wfull;
        int errors_rempty;
        int errortime_rempty;
        int errors_rdata;
        int errortime_rdata;
        int clocks;
    } stats;
    stats stats1;

    // two independent clocks with run-time programmable half periods (see stimulus_gen)
    reg wclk = 0, rclk = 0;
    int wh, rh;

    logic       wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;
    logic       wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    stimulus_gen stim1 (.wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata, .wh, .rh);

    RefModule good1 (
        .wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata,
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );

    TopModule top_module1 (
        .wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata,
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { wfull_ref, rempty_ref, rdata_ref } ===
                      ( { wfull_ref, rempty_ref, rdata_ref } ^ { wfull_dut, rempty_dut, rdata_dut } ^ { wfull_ref, rempty_ref, rdata_ref } ) );

    task tb_sample;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
            if (stats1.errors_wfull == 0) stats1.errortime_wfull = $time;
            stats1.errors_wfull++;
        end
        if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
            if (stats1.errors_rempty == 0) stats1.errortime_rempty = $time;
            stats1.errors_rempty++;
        end
        if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
            if (stats1.errors_rdata == 0) stats1.errortime_rdata = $time;
            stats1.errors_rdata++;
        end
    endtask

    // Sample 1 time unit before every transition of either clock.
    initial begin
        #7;
        forever begin
            tb_sample();
            #1 wclk = ~wclk;
            #(wh - 1);
        end
    end
    initial begin
        #11;
        forever begin
            tb_sample();
            #1 rclk = ~rclk;
            #(rh - 1);
        end
    end

    final begin
        if (stats1.errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", stats1.errors_wfull, stats1.errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (stats1.errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", stats1.errors_rempty, stats1.errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (stats1.errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", stats1.errors_rdata, stats1.errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
