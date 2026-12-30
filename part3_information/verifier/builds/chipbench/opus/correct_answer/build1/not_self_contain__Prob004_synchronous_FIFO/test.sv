`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  winc;
    reg  rinc;
    reg  [7:0] wdata;
    wire wfull_ref;
    wire wfull_dut;
    wire rempty_ref;
    wire rempty_dut;
    wire [7:0] rdata_ref;
    wire [7:0] rdata_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_wfull = 0, errt_wfull = 0;
    reg en_wfull = 1'b1;     // per-output compare enable
    integer err_rempty = 0, errt_rempty = 0;
    reg en_rempty = 1'b1;     // per-output compare enable
    integer err_rdata = 0, errt_rdata = 0;
    reg en_rdata = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_wfull && (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref))) begin
                    if (err_wfull == 0) errt_wfull = $time;
                    err_wfull = err_wfull + 1; bad = 1'b1;
                end
                if (en_rempty && (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref))) begin
                    if (err_rempty == 0) errt_rempty = $time;
                    err_rempty = err_rempty + 1; bad = 1'b1;
                end
                if (en_rdata && (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref))) begin
                    if (err_rdata == 0) errt_rdata = $time;
                    err_rdata = err_rdata + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, pw, pr, n;
    integer cov_full = 0, cov_empty = 0, cov_rw = 0;
    reg flag_ok = 1'b0;                 // flags compared from the first edge after reset release
    always @(*) begin en_wfull = flag_ok; en_rempty = flag_ok; end
    always @(posedge clk) begin
        if (rst_n) flag_ok <= 1'b1; else flag_ok <= 1'b0;
        if (wfull_ref) cov_full = cov_full + 1;
        if (rempty_ref) cov_empty = cov_empty + 1;
        if (winc && rinc) cov_rw = cov_rw + 1;
    end
    always @(negedge rst_n) flag_ok = 1'b0;

    // inputs for the next edge are chosen just after an edge, from the reference flags:
    // no write while full, no read while empty (behaviour not specified by the task)
    task drive;
        begin
            #1;
            winc = (({$random} % 100) < pw) && !wfull_ref;
            rinc = (({$random} % 100) < pr) && !rempty_ref;
            wdata = $random;
        end
    endtask

    initial begin
        rst_n = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        @(posedge clk); #1 winc = 1'b1; wdata = 8'hA5;            // single write, then read it back
        @(posedge clk); #1 winc = 1'b0; rinc = 1'b1;
        @(posedge clk); #1 rinc = 1'b0;
        @(posedge clk); #1 winc = 1'b1; rinc = 1'b0; wdata = 8'h11;   // write + simultaneous r/w
        @(posedge clk); #1 winc = 1'b1; rinc = 1'b1; wdata = 8'h22;
        @(posedge clk); #1 winc = 1'b0; rinc = 1'b1;
        @(posedge clk); #1 rinc = 1'b0;
        for (i = 0; i < 24; i = i + 1) begin
            case (i % 6)
                0: begin pw = 95; pr = 5;  end      // fill up to full
                1: begin pw = 60; pr = 60; end      // simultaneous traffic near full
                2: begin pw = 5;  pr = 95; end      // drain to empty
                3: begin pw = 50; pr = 50; end
                4: begin pw = 100; pr = 100; end    // read+write every cycle
                default: begin pw = 30; pr = 70; end
            endcase
            n = 60 + {$random} % 60;
            repeat (n) begin @(posedge clk); drive(); end
            if (i == 7 || i == 15) begin
                // asynchronous reset while the FIFO holds data
                #3 rst_n = 1'b0;
                @(posedge clk); @(posedge clk); #3 rst_n = 1'b1;
            end
        end
        @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        $display("Hint: coverage: %0d full samples, %0d empty samples, %0d cycles with read+write", cov_full, cov_empty, cov_rw);
        if (err_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", err_wfull, errt_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (err_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", err_rempty, errt_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (err_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", err_rdata, errt_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule

// Dual-port RAM provided by the task (the candidate must not define it).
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
