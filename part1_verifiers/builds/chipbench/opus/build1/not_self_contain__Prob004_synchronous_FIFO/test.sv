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
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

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

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_wfull = 0, errt_wfull = 0;
    integer err_rempty = 0, errt_rempty = 0;
    integer err_rdata = 0, errt_rdata = 0;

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

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin   // reference X bits = don't care
                if (err_wfull == 0) errt_wfull = $time;
                err_wfull = err_wfull + 1;
                bad = 1'b1;
            end
            if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin   // reference X bits = don't care
                if (err_rempty == 0) errt_rempty = $time;
                err_rempty = err_rempty + 1;
                bad = 1'b1;
            end
            if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin   // reference X bits = don't care
                if (err_rdata == 0) errt_rdata = $time;
                err_rdata = err_rdata + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    // drive one cycle; a write together with a read while the FIFO is full is not specified
    // (write blocked vs. pass-through) and is never generated
    task automatic drive(input bit w, input bit r);
        @(negedge clk);
        winc = w; rinc = r; wdata = $urandom;
        if (wfull_ref === 1'b1 && w && r) winc = 1'b0;
    endtask
    task automatic tb_reset(input integer ncyc);
        @(negedge clk); rst_n = 1'b0; chk_en = 1'b0; winc = $urandom; rinc = $urandom;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1; winc = 0; rinc = 0;
    endtask

    initial begin : stimulus

        integer k, pw, pr;
        chk_en = 1'b0; rst_n = 1'b0; winc = 0; rinc = 0; wdata = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1;
        drive(0, 0); drive(0, 1); drive(0, 1);                       // reads while empty are ignored
        repeat (20) drive(1, 0);                                     // fill: full after 16, extra writes ignored
        repeat (20) drive(0, 1);                                     // drain: empty after 16, extra reads ignored
        drive(1, 1); drive(1, 1); drive(0, 1); drive(0, 1);          // simultaneous r/w at empty / one entry
        repeat (15) drive(1, 0); repeat (6) drive(1, 1); drive(1, 0); drive(1, 0); repeat (4) drive(0, 1);
        repeat (20) drive(0, 1);
        for (k = 0; k < 6000; k = k + 1) begin
            case ((k / 500) % 4)
                0: begin pw = 50; pr = 50; end
                1: begin pw = 80; pr = 30; end
                2: begin pw = 30; pr = 80; end
                default: begin pw = 95; pr = 95; end
            endcase
            drive(($urandom % 100) < pw, ($urandom % 100) < pr);
            if (k % 1500 == 1400) tb_reset(1 + $urandom % 3);
        end
        drive(0, 0); repeat (3) @(negedge clk);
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
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
