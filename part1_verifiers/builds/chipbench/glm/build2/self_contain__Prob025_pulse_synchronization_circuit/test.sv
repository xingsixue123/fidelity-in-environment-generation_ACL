`timescale 1ns/1ns
module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    logic rst_n;
    logic data_in;
    wire data_out_ref;
    wire data_out_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (data_out_ref !== data_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #2 clk_fast = ~clk_fast; end
    initial begin #1; forever #20 clk_slow = ~clk_slow; end

    RefModule ref_i (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref)
    );

    TopModule dut_i (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut)
    );

    initial begin
rst_n=0; repeat (20) @(posedge clk_fast); #1 check(); rst_n=1;
    repeat (1000) begin
        @(posedge clk_fast); data_in=$urandom&1; #1 check();
        @(posedge clk_slow); #1 check();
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
