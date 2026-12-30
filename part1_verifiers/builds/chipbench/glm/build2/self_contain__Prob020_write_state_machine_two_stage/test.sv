`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst;
    logic data;
    wire reg flag_ref;
    wire reg flag_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (flag_ref !== flag_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut)
    );

    initial begin
rst=0; repeat (3) @(posedge clk); #1 check(); rst=1;
    repeat (2000) begin @(negedge clk); #1; data=$urandom&1; #1 check(); @(posedge clk); #1 check(); end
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
