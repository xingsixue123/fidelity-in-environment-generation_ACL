`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic set;
    logic [3:0] set_num;
    wire reg zero_ref;
    wire reg zero_dut;
    wire reg [3:0] number_ref;
    wire reg [3:0] number_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (zero_ref !== zero_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (number_ref !== number_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_ref),
        .number(number_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_dut),
        .number(number_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1000) begin
        @(negedge clk); #1; set=$urandom&1; set_num=$urandom; #1 check();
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
