`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  wrstn;
    reg  rrstn;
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

    // ---------------- two unrelated clocks ----------------
    // wclk edges always fall on multiples of 10 ps, rclk edges on 5 + multiples of 10 ps, so the
    // two clocks never have simultaneous edges; the half periods change between test phases.
    integer hw = 20, hr = 30;            // half periods (multiples of 10)
    reg wclk = 1'b0, rclk = 1'b0;
    initial forever begin #(hw) wclk = ~wclk; end
    initial begin #5; forever begin #(hr) rclk = ~rclk; end end
    reg started = 1'b0;
    always @(posedge wclk) begin #1; if (started) check(); end
    always @(posedge rclk) begin #1; if (started) check(); end
    integer pw = 50, pr = 50;            // write / read request probability in percent

    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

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


    // write side stimulus (does not look at the flags: writes to a full FIFO must be ignored)
    always @(posedge wclk) begin
        winc  <= ({$random} % 100) < pw;
        wdata <= $random;
    end
    // read side stimulus (reads from an empty FIFO must be ignored)
    always @(posedge rclk) begin
        rinc <= ({$random} % 100) < pr;
    end

    integer ph;
    integer cov_w = 0, cov_r = 0, cov_full = 0, cov_empty = 0;
    always @(posedge wclk) if (wrstn && winc && !wfull_ref) cov_w = cov_w + 1;
    always @(posedge rclk) if (rrstn && rinc && !rempty_ref) cov_r = cov_r + 1;
    always @(posedge wclk) if (wfull_ref) cov_full = cov_full + 1;
    always @(posedge rclk) if (rempty_ref) cov_empty = cov_empty + 1;
    task phase;
        input integer t_hw, t_hr, t_pw, t_pr, t_len;
        begin
            hw = t_hw; hr = t_hr; pw = t_pw; pr = t_pr;
            #(t_len);
        end
    endtask
    task do_reset;
        begin
            // both domains reset together, asserted/released away from any clock edge
            #(13 - ($time % 10));             // time = 3 mod 10
            wrstn = 1'b0; rrstn = 1'b0;
            #(200);
            #(17 - ($time % 10));             // time = 7 mod 10
            wrstn = 1'b1; rrstn = 1'b1;
        end
    endtask

    initial begin
        wrstn = 1'b0; rrstn = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;
        #3 started = 1'b1;
        #300;
        #(17 - ($time % 10)); wrstn = 1'b1; rrstn = 1'b1;
        // fill completely (write fast, no reads), then drain
        phase(10, 30, 90, 0, 4000);
        phase(10, 30, 0, 90, 6000);
        phase(30, 10, 80, 0, 6000);
        phase(30, 10, 0, 80, 4000);
        // mixed traffic with various clock ratios
        phase(20, 30, 50, 50, 12000);
        phase(10, 70, 60, 90, 12000);
        phase(70, 10, 90, 40, 16000);
        phase(30, 40, 70, 30, 12000);
        phase(40, 30, 30, 70, 12000);
        do_reset();
        phase(10, 10, 70, 60, 8000);
        phase(20, 50, 100, 100, 12000);
        phase(50, 20, 100, 100, 12000);
        // reset while the FIFO holds data
        phase(10, 40, 90, 10, 4000);
        do_reset();
        phase(30, 20, 40, 60, 12000);
        phase(10, 20, 95, 5, 6000);
        phase(60, 10, 50, 50, 12000);
        phase(10, 60, 50, 50, 12000);
        phase(20, 20, 0, 100, 4000);
        #100 $finish;
    end


    final begin
        $display("Hint: coverage: %0d writes, %0d reads accepted, %0d full samples, %0d empty samples", cov_w, cov_r, cov_full, cov_empty);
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
