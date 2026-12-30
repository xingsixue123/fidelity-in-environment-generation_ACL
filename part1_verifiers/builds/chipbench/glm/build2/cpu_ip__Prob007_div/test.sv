`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    wire [63:0] result_o_ref;
    wire [63:0] result_o_dut;
    wire ready_o_ref;
    wire ready_o_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (result_o_ref !== result_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (ready_o_ref !== ready_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut)
    );

    initial begin
rst=1; start_i=0; annul_i=0; signed_div_i=0; opdata1_i=0; opdata2_i=0;
    repeat (4) @(posedge clk); #1 check(); rst=0;
    repeat (50) begin
        @(negedge clk); #1;
        signed_div_i = $urandom & 1; opdata1_i = $urandom; opdata2_i = $urandom;
        start_i = 1; annul_i = 0;
        repeat (38) begin @(posedge clk); #1 check(); end
        @(negedge clk); #1 start_i=0; @(posedge clk); #1 check();
    end
    opdata2_i = 0; start_i=1; repeat (5) begin @(posedge clk); #1 check(); end
    start_i=0; @(posedge clk); #1 check();
    annul_i=1; @(posedge clk); #1 check(); annul_i=0; start_i=1;
    repeat (10) begin @(posedge clk); #1 check(); end
    start_i=0; @(posedge clk); #1 check();
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
