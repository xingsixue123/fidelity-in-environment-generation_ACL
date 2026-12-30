`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    wire [15:0] lcm_out_ref;
    wire [15:0] lcm_out_dut;
    wire [7:0] mcd_out_ref;
    wire [7:0] mcd_out_dut;
    wire vld_out_ref;
    wire vld_out_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (lcm_out_ref !== lcm_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (mcd_out_ref !== mcd_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (vld_out_ref !== vld_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (300) begin
        @(negedge clk); #1; vld_in=$urandom&1; A=$urandom; B=$urandom; #1 check();
        repeat (20) begin @(posedge clk); #1 check(); end
    end
    A=0; B=0; vld_in=1; @(posedge clk); vld_in=0; repeat (5) begin @(posedge clk); #1 check(); end
    A=0; B=7; vld_in=1; @(posedge clk); vld_in=0; repeat (5) begin @(posedge clk); #1 check(); end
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
