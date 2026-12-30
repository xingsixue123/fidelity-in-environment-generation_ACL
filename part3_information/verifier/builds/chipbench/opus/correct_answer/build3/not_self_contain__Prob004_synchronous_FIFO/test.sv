`timescale 1 ps/1 ps

// Synchronous FIFO, instantiated with WIDTH=8, DEPTH=16: fill past full, drain past empty, random traffic
// with several write/read rates, resets while holding data. Cycle-accurate flags.
// Not exercised (unspecified): winc=1 together with rinc=1 while the FIFO is full (whether that write is accepted).
// The reset is not specified as synchronous or asynchronous: it is held over several edges and outputs are not
// compared until one edge in reset has passed. rdata is compared only after a read since the last reset.
module tb();
    logic rst_n;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire wfull_ref, wfull_dut;
    wire rempty_ref, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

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

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    bit rd_valid = 0;
    always @(posedge clk)
        if (!rst_n) rd_valid <= 0;
        else if (rinc && !rempty_ref) rd_valid <= 1;
    always @* en_rdata = rd_valid;
    task automatic drive(input int pw, input int pr);
        winc = ($urandom_range(0, 99) < pw); rinc = ($urandom_range(0, 99) < pr); wdata = $urandom;
        if (wfull_ref && winc && rinc) winc = 0;      // unspecified case avoided
    endtask
    task automatic traffic(input int n, input int pw, input int pr);
        repeat (n) begin drive(pw, pr); @(negedge clk); end
    endtask
    task automatic do_reset();
        rst_n = 0; winc = 0; rinc = 0; chk_en = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat ($urandom_range(1, 3)) @(negedge clk);
        rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0; winc = 0; rinc = 0; wdata = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat (2) @(negedge clk);
        rst_n = 1;
        traffic(22, 100, 0);
        traffic(4, 0, 0);
        traffic(22, 0, 100);
        traffic(40, 100, 50);
        traffic(40, 50, 100);
        traffic(400, 60, 50);
        traffic(400, 50, 60);
        traffic(300, 90, 90);
        traffic(300, 30, 30);
        traffic(20, 100, 0);
        do_reset();
        traffic(300, 70, 40);
        do_reset();
        traffic(300, 40, 70);
        traffic(20, 100, 0);
        traffic(20, 100, 100);
        traffic(30, 0, 100);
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
