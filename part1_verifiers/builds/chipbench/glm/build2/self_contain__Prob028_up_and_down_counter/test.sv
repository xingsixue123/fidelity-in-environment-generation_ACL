`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic mode;
    wire reg [3:0] number_ref;
    wire reg [3:0] number_dut;
    wire reg zero_ref;
    wire reg zero_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (number_ref !== number_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (zero_ref !== zero_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (100) begin @(negedge clk); #1; mode=$urandom&1; #1 check(); @(posedge clk); #1 check(); end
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
