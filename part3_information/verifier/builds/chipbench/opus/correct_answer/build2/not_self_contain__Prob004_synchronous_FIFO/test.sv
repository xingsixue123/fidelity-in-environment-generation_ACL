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

// Clock: posedge at 5,15,...; inputs change right after negedges; outputs compared 1 ps before every clock edge.
// winc is only driven while the FIFO is not full and rinc only while it is not empty (over/underflow
// behaviour is not specified for this FIFO). rdata is compared in the cycle after each accepted read.
module tb();
    localparam WIDTH = 8, DEPTH = 16;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic             rst_n;
    logic             winc, rinc;
    logic [WIDTH-1:0] wdata;
    wire              wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [WIDTH-1:0]  rdata_ref, rdata_dut;

    RefModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) good1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) top_module1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_wfull = 0, errt_wfull = 0, err_rempty = 0, errt_rempty = 0, err_rdata = 0, errt_rdata = 0;
    bit flags_en = 0;   // flags compared (off at start and right after an asynchronous/synchronous reset assertion)
    bit rd_chk   = 0;   // a read was accepted at the last posedge -> rdata compared during this cycle

    always @(posedge clk) rd_chk <= (rst_n === 1'b1) && (rinc === 1'b1) && (rempty_ref === 1'b0);

    task automatic check();
        bit bad;
        bad = 0;
        samples++;
        if (flags_en && wfull_ref !== wfull_dut) begin
            bad = 1; if (err_wfull == 0) errt_wfull = $time; err_wfull++;
        end
        if (flags_en && rempty_ref !== rempty_dut) begin
            bad = 1; if (err_rempty == 0) errt_rempty = $time; err_rempty++;
        end
        if (rd_chk && rdata_ref !== rdata_dut) begin
            bad = 1; if (err_rdata == 0) errt_rdata = $time; err_rdata++;
        end
        if (bad) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // one clock cycle of stimulus: want_w/want_r are requests, gated by the reference flags
    task automatic cyc(input bit want_w, input bit want_r);
        @(negedge clk);
        winc  = want_w && !wfull_ref;
        rinc  = want_r && !rempty_ref;
        wdata = $urandom;
    endtask

    task automatic do_reset(input int n);
        @(negedge clk);
        winc = 0; rinc = 0;
        flags_en = 0;          // reset type (sync/async) is not specified: skip until a posedge has passed in reset
        rst_n = 0;
        @(posedge clk); #1 flags_en = 1;
        repeat (n) @(negedge clk);
        rst_n = 1;
    endtask

    int i, k, pw, pr;
    initial begin
        rst_n = 1'b1; winc = 0; rinc = 0; wdata = 0;
        #1 rst_n = 1'b0;
        @(posedge clk); #1 flags_en = 1;
        repeat (2) @(negedge clk);
        rst_n = 1'b1;

        // simple write/read
        repeat (5) cyc(1, 0);
        repeat (7) cyc(0, 1);
        // fill completely (keep requesting while full), then drain completely
        repeat (DEPTH + 4) cyc(1, 0);
        repeat (3) cyc(0, 0);
        repeat (DEPTH + 4) cyc(0, 1);
        // single-entry ping-pong and simultaneous read/write at 1 entry
        cyc(1, 0);
        repeat (20) cyc(1, 1);
        repeat (3) cyc(0, 1);
        // simultaneous read/write while full / one below full
        repeat (DEPTH) cyc(1, 0);
        repeat (10) cyc(1, 1);
        cyc(0, 1);
        repeat (10) cyc(1, 1);
        repeat (DEPTH + 2) cyc(0, 1);
        // alternating patterns
        for (i = 0; i < 40; i++) cyc(i[0], !i[0]);
        for (i = 0; i < 40; i++) cyc(1, i % 3 == 0);
        for (i = 0; i < 60; i++) cyc(i % 3 == 0, 1);
        // random phases with different write/read rates
        for (k = 0; k < 12; k++) begin
            pw = $urandom_range(10, 95);
            pr = $urandom_range(10, 95);
            for (i = 0; i < 120; i++) cyc($urandom_range(0, 99) < pw, $urandom_range(0, 99) < pr);
            if (k == 5) begin
                // reset with data inside the FIFO
                repeat (DEPTH / 2) cyc(1, 0);
                do_reset(2);
                repeat (3) cyc(0, 1);     // empty after reset: reads are not issued
                repeat (6) cyc(1, 0);
                repeat (8) cyc(0, 1);
            end
            if (k == 8) begin
                repeat (DEPTH + 1) cyc(1, 0);
                do_reset(3);
                repeat (DEPTH + 2) cyc(1, 0);
                repeat (DEPTH + 2) cyc(0, 1);
            end
        end
        repeat (DEPTH + 2) cyc(0, 1);
        repeat (3) cyc(0, 0);
        #1 $finish;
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
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
