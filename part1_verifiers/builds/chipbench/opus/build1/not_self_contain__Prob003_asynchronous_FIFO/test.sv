`timescale 1 ps/1 ps

// dual-port RAM provided by the task (the design must not define it)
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
    // Two independent clocks. All half periods are even and wclk starts at time 0 while rclk
    // starts at time 1, so wclk edges are always at even and rclk edges at odd times: the two
    // domains never have coincident edges (no simulation race on the synchronisers).
    integer whalf = 10, rhalf = 14;
    reg wclk = 1'b0, rclk = 1'b0;
    initial forever #(whalf) wclk = ~wclk;
    initial begin #1; forever #(rhalf) rclk = ~rclk; end

    logic       wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;
    wire        wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    wire  [7:0] rdata_ref, rdata_dut;

    reg chk_en = 1'b1;
    integer errors = 0, samples = 0;
    integer err_wfull = 0, errt_wfull = 0, err_rempty = 0, errt_rempty = 0, err_rdata = 0, errt_rdata = 0;
    integer pw = 50, pr = 50;            // write / read request probabilities (%)

    RefModule #(.WIDTH(8), .DEPTH(16)) good1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );

    TopModule #(.WIDTH(8), .DEPTH(16)) top_module1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    // write-domain sample (wfull), 2 ps after each wclk edge
    task automatic sample_w;
        if (chk_en) begin
            samples = samples + 1;
            if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
                if (err_wfull == 0) errt_wfull = $time;
                err_wfull = err_wfull + 1;
                errors = errors + 1;
            end
        end
    endtask
    // read-domain sample (rempty, rdata), 2 ps after each rclk edge; reference X bits = don't care
    task automatic sample_r;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
                if (err_rempty == 0) errt_rempty = $time;
                err_rempty = err_rempty + 1; bad = 1'b1;
            end
            if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
                if (err_rdata == 0) errt_rdata = $time;
                err_rdata = err_rdata + 1; bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask
    always @(posedge wclk) begin #2 sample_w; end
    always @(negedge wclk) begin #2 sample_w; end
    always @(posedge rclk) begin #2 sample_r; end
    always @(negedge rclk) begin #2 sample_r; end

    // request generators: inputs of each domain change at that domain's falling edge
    reg run = 1'b0;
    always @(negedge wclk) begin
        if (run) begin winc <= (($urandom % 100) < pw); wdata <= $urandom; end
        else winc <= 1'b0;
    end
    always @(negedge rclk) begin
        if (run) rinc <= (($urandom % 100) < pr);
        else rinc <= 1'b0;
    end

    // both domains are reset together; assertion and release happen 2 ps after a wclk falling
    // edge (an even time that is never an edge of either clock)
    task automatic reset_both(input integer ncyc);
        @(negedge wclk); #2 wrstn = 1'b0; rrstn = 1'b0;
        repeat (ncyc) @(negedge wclk);
        repeat (2) @(negedge rclk);
        @(negedge wclk); #2 wrstn = 1'b1; rrstn = 1'b1;
    endtask

    task automatic phase(input integer wh, input integer rh, input integer p_w, input integer p_r, input integer nw);
        whalf = wh; rhalf = rh; pw = p_w; pr = p_r;
        repeat (nw) @(negedge wclk);
    endtask

    initial begin : stimulus
        wrstn = 1'b0; rrstn = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;
        #100;
        @(negedge wclk); #2 wrstn = 1'b1; rrstn = 1'b1;
        run = 1'b1;
        // fill completely (writes while full are ignored), then drain completely
        phase(10, 14, 100, 0, 30);
        phase(10, 14, 0, 100, 40);
        // similar clock speeds, different loads
        phase(10, 14, 50, 50, 600);
        phase(10, 14, 90, 30, 300);
        phase(10, 14, 30, 90, 300);
        // fast write / slow read
        phase(4, 26, 70, 90, 800);
        phase(4, 26, 30, 100, 600);
        // slow write / fast read
        phase(30, 6, 90, 60, 300);
        phase(30, 6, 100, 20, 200);
        reset_both(3);
        phase(12, 10, 100, 100, 400);
        phase(8, 8, 60, 60, 400);       // equal frequencies, fixed phase offset
        phase(6, 40, 100, 100, 600);
        // reset while the FIFO holds data
        phase(10, 14, 100, 0, 10);
        reset_both(2);
        phase(10, 14, 50, 50, 400);
        phase(20, 4, 100, 100, 200);
        phase(4, 20, 100, 100, 600);
        run = 1'b0;
        repeat (20) @(negedge wclk);
        repeat (10) @(negedge rclk);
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
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
