`timescale 1 ps/1 ps

// Provided by the task ("the final evaluation compiles this module together with TopModule.sv").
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

// wclk: period 20, all edges at even times (posedges 10,30,...). rclk: edges at odd times, half period
// changed between phases (always even) -> the two clocks never have coincident edges.
// wfull is compared 2 ps before every wclk edge, rempty (and rdata after an accepted read) 2 ps before every
// rclk edge. Writes while full and reads while empty are issued on purpose (they must be ignored).
module tb();
    localparam WIDTH = 8, DEPTH = 16;

    reg wclk = 0, rclk = 0;
    int rhalf = 22;
    logic             wrstn, rrstn, winc, rinc;
    logic [WIDTH-1:0] wdata;
    wire              wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [WIDTH-1:0]  rdata_ref, rdata_dut;

    RefModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) good1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) top_module1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_wfull = 0, errt_wfull = 0, err_rempty = 0, errt_rempty = 0, err_rdata = 0, errt_rdata = 0;
    bit rd_chk = 0;    // a read was accepted at the last rclk posedge -> rdata compared until the next rclk posedge

    always @(posedge rclk) rd_chk <= (rrstn === 1'b1) && (rinc === 1'b1) && (rempty_ref === 1'b0);

    task automatic err(inout int cnt, inout int t);
        if (cnt == 0) t = $time;
        cnt++;
        if (errors == 0) errortime = $time;
        errors++;
    endtask

    task automatic check_w();
        samples++;
        if (wfull_ref !== wfull_dut) err(err_wfull, errt_wfull);
    endtask

    task automatic check_r();
        samples++;
        if (rempty_ref !== rempty_dut) err(err_rempty, errt_rempty);
        else if (rd_chk && rdata_ref !== rdata_dut) err(err_rdata, errt_rdata);
    endtask

    // clocks + sampling 2 ps before each edge
    initial begin
        #8;
        forever begin check_w(); #2 wclk = ~wclk; #8; end
    end
    int h;
    initial begin
        #1;
        forever begin check_r(); #2 rclk = ~rclk; h = rhalf; #(h - 2); end
    end

    // stimulus: independent write and read agents with request probabilities pw / pr (percent)
    int pw = 0, pr = 0;
    bit stim_on = 0;
    always @(negedge wclk) begin
        winc  <= stim_on && ($urandom_range(0, 99) < pw);
        wdata <= $urandom;
    end
    always @(negedge rclk) begin
        rinc  <= stim_on && ($urandom_range(0, 99) < pr);
    end

    task automatic wcycles(input int n);
        repeat (n) @(posedge wclk);
    endtask

    task automatic phase(input int half, input int p_w, input int p_r, input int nw);
        rhalf = half; pw = p_w; pr = p_r;
        wcycles(nw);
    endtask

    task automatic reset_both(input int extra);
        // asynchronous assertion at an even time that is not a wclk edge (and rclk edges are odd)
        @(posedge wclk); #4;
        wrstn = 0; rrstn = 0;
        stim_on = 0;
        #2;
        repeat (2 + extra) @(negedge wclk);
        #2 wrstn = 1;
        @(negedge rclk); #2 rrstn = 1;
        wcycles(2);
        stim_on = 1;
    endtask

    initial begin
        wrstn = 1; rrstn = 1; winc = 0; rinc = 0; wdata = 0;
        #1 wrstn = 0; rrstn = 0;
        #60;
        #2 wrstn = 1;          // t = 63, not a clock edge
        #2 rrstn = 1;          // t = 65
        wcycles(2);
        stim_on = 1;

        // slow reader: fill completely (with writes attempted while full), then drain (reads attempted while empty)
        phase(22, 100, 0, 30);
        phase(22, 0, 0, 6);
        phase(22, 0, 100, 60);
        phase(22, 0, 0, 4);
        phase(22, 60, 90, 300);
        phase(22, 90, 40, 200);
        // fast reader
        phase(6, 0, 100, 10);
        phase(6, 100, 0, 30);
        phase(6, 0, 100, 20);
        phase(6, 50, 60, 300);
        phase(6, 95, 30, 200);
        // reset in the middle of traffic, with data in the FIFO
        phase(14, 100, 10, 12);
        reset_both(0);
        phase(14, 70, 70, 300);
        phase(10, 80, 80, 250);
        phase(10, 100, 0, 25);
        reset_both(2);
        phase(48, 100, 100, 200);
        phase(48, 30, 100, 200);
        phase(4, 100, 20, 200);
        phase(4, 0, 100, 30);
        phase(18, 100, 100, 300);
        phase(30, 50, 50, 300);
        phase(30, 0, 100, 60);
        stim_on = 0;
        wcycles(8);
        $finish;
    end

    final begin
        if (err_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", err_wfull, errt_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (err_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", err_rempty, errt_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (err_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", err_rdata, errt_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
