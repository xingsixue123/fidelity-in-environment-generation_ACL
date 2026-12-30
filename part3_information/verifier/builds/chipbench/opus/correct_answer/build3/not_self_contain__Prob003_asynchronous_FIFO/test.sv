`timescale 1 ps/1 ps

// Asynchronous FIFO, instantiated with WIDTH=8, DEPTH=16.
// Clocks: all wclk edges at t = 0 (mod 10), all rclk edges at t = 3 (mod 10), so edges never coincide; the
// half periods are changed between phases (read slower / faster / equal / much slower than write).
// winc/wdata change 1 ps after a wclk rising edge, rinc 1 ps after an rclk rising edge. All outputs are
// sampled 1 ps before every edge of either clock, cycle-accurately (flag timing as specified).
// rdata is compared only after a read has been accepted since the last reset (before that it is the
// uninitialised/old RAM output). Both resets are asserted together and released separately, away from edges.
module tb();
    logic wclk;
    logic rclk;
    logic wrstn;
    logic rrstn;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire wfull_ref, wfull_dut;
    wire rempty_ref, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    int hw = 50, hr = 80;            // half periods (multiples of 10)
    initial begin wclk = 0; forever begin #(hw - 1); check(); #1 wclk = ~wclk; end end
    initial begin rclk = 0; #3; forever begin #(hr - 1); check(); #1 rclk = ~rclk; end end

    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_wfull = 1;
    bit en_rempty = 1;
    bit en_rdata = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_wfull && wfull_ref !== 'x && wfull_ref !== wfull_dut) note(0, bad);
            if (en_rempty && rempty_ref !== 'x && rempty_ref !== rempty_dut) note(1, bad);
            if (en_rdata && rdata_ref !== 'x && rdata_ref !== rdata_dut) note(2, bad);
            if (bad) errors++;
        end
    endtask

    // (sampling is done by the clock generators, 1 ps before every edge of either clock)

    bit rd_valid = 0;
    always @(posedge rclk or negedge rrstn)
        if (!rrstn) rd_valid <= 0;
        else if (rinc && !rempty_ref) rd_valid <= 1;
    always @* en_rdata = rd_valid;

    task automatic align5();          // move to a time = 5 (mod 10): no edge, sample or input change there
        #(15 - ($time % 10));
        if ($time % 10 != 5) #((15 - ($time % 10)) % 10);
    endtask
    task automatic do_reset();
        align5();
        wrstn = 0; rrstn = 0; winc = 0; rinc = 0;
        #(10 * ((hw > hr ? hw : hr) / 10) * 6);
        align5(); wrstn = 1;
        #(10 * $urandom_range(0, 20));
        align5(); rrstn = 1;
    endtask
    task automatic wr_phase(input int n, input int pw);
        repeat (n) begin @(posedge wclk); #1; winc = ($urandom_range(0, 99) < pw); wdata = $urandom; end
        @(posedge wclk); #1; winc = 0;
    endtask
    task automatic rd_phase(input int n, input int pr);
        repeat (n) begin @(posedge rclk); #1; rinc = ($urandom_range(0, 99) < pr); end
        @(posedge rclk); #1; rinc = 0;
    endtask
    task automatic traffic(input int n, input int pw, input int pr);
        fork
            wr_phase(n, pw);
            rd_phase((n * hw) / hr, pr);
        join
    endtask

    initial begin : stimulus
        wrstn = 1; rrstn = 1; winc = 0; rinc = 0; wdata = 0;
        #5 wrstn = 0; rrstn = 0;
        #1 chk_en = 1;
        #1000; align5(); wrstn = 1; #20; align5(); rrstn = 1;
        // fill beyond full with no reads, then drain beyond empty
        wr_phase(24, 100);
        wr_phase(10, 0);
        rd_phase(24, 100);
        rd_phase(6, 0);
        // fill/drain again with partial reads/writes interleaved
        traffic(40, 90, 20);
        traffic(60, 20, 95);
        // random traffic at several clock ratios
        hw = 50; hr = 80;  traffic(300, 70, 50);
        hw = 80; hr = 30;  traffic(300, 60, 40);
        hw = 50; hr = 50;  traffic(300, 50, 50);
        do_reset();
        hw = 30; hr = 170; traffic(300, 30, 90);
        traffic(100, 90, 90);
        hw = 170; hr = 30; traffic(150, 90, 30);
        traffic(150, 95, 95);
        // reset while the FIFO holds data
        hw = 40; hr = 60; wr_phase(12, 100);
        do_reset();
        traffic(200, 60, 60);
        wr_phase(20, 100); rd_phase(30, 100);
        #2000;
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule

// Provided dual-port RAM (the specification states that it is compiled together with the design).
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
