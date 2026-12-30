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

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic       winc,
    output logic       rinc,
    output logic [7:0] wdata
);
    // one clock cycle: inputs change right after posedge
    task automatic cyc(input bit w, input bit r);
        @(posedge clk);
        winc <= w; rinc <= r; wdata <= $urandom;
    endtask

    task automatic run(input int n, input int pw, input int pr); // probabilities in percent
        repeat (n) cyc(($urandom % 100) < pw, ($urandom % 100) < pr);
    endtask

    // asynchronous assertion in the middle of a cycle, held for n posedges, released
    // either synchronously (at a posedge) or in the middle of the following cycle
    task automatic reset_mid(input int n, input bit release_mid);
        @(negedge clk); #2 rst_n = 1'b0;
        repeat (n) @(posedge clk);
        if (release_mid) #3 rst_n = 1'b1;
        else rst_n <= 1'b1;
    endtask

    initial begin
        rst_n <= 1'b0; winc <= 1'b0; rinc <= 1'b0; wdata <= 8'h00;
        repeat (2) @(posedge clk);
        winc <= 1'b1; wdata <= 8'hA5;               // write request while still in reset
        @(posedge clk); rst_n <= 1'b1; winc <= 1'b0;

        // reads while empty are ignored
        repeat (3) cyc(0, 1);
        // single write, then read immediately afterwards
        cyc(1, 0); cyc(0, 1); cyc(0, 1); cyc(0, 0);
        // write + read in the same cycle while empty: only the write happens
        cyc(1, 1); cyc(0, 0); cyc(0, 1); cyc(0, 0);
        // fill to full (16), plus extra writes that must be ignored
        repeat (16) cyc(1, 0);
        repeat (4) cyc(1, 0);
        // write + read while full: only the read happens
        cyc(1, 1); cyc(1, 1); cyc(0, 0); cyc(1, 0); cyc(1, 1); cyc(0, 0);
        // drain completely, plus extra reads
        repeat (18) cyc(0, 1);
        cyc(0, 0);
        // pointer wrap-around: several full/empty cycles
        repeat (3) begin
            repeat (17) cyc(1, 0);
            repeat (17) cyc(0, 1);
        end
        // streaming with simultaneous read/write at various fill levels
        repeat (5) cyc(1, 0);
        repeat (40) cyc(1, 1);
        repeat (10) cyc(1, 0);
        repeat (40) cyc(1, 1);
        repeat (20) cyc(0, 1);
        // reset while partially full (released synchronously)
        repeat (7) cyc(1, 0);
        reset_mid(2, 0);
        cyc(0, 1); cyc(0, 1); cyc(1, 0); cyc(0, 1); cyc(0, 0);
        // reset while full (released mid-cycle), with requests active during reset
        repeat (17) cyc(1, 0);
        winc <= 1'b1; rinc <= 1'b1;
        reset_mid(3, 1);
        repeat (20) cyc(1, 1);
        repeat (20) cyc(0, 1);

        // random phases: write-heavy (full), read-heavy (empty), balanced, bursty
        repeat (6) begin
            run(150, 80, 30);
            run(150, 30, 80);
            run(150, 60, 60);
            run(100, 95, 95);
            reset_mid(1 + $urandom % 3, $urandom % 2);
            run(100, 50, 50);
        end
        @(posedge clk);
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

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, winc, rinc;
    logic [7:0] wdata;
    logic       wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    stimulus_gen stim1 (.clk, .rst_n, .winc, .rinc, .wdata);

    RefModule good1 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );

    TopModule top_module1 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { wfull_ref, rempty_ref, rdata_ref } ===
                      ( { wfull_ref, rempty_ref, rdata_ref } ^ { wfull_dut, rempty_dut, rdata_dut } ^ { wfull_ref, rempty_ref, rdata_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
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
        #1;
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
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
