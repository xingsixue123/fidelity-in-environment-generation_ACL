`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    wire [7:0] d_ref;
    wire [7:0] d_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (d_ref !== d_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1000) begin
        @(negedge clk); #1; a=$urandom; b=$urandom; c=$urandom; #1 check();
        @(posedge clk); #1 check();
    end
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
