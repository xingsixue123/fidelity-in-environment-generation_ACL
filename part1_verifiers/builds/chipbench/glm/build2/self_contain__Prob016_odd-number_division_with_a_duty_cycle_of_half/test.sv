`timescale 1ns/1ns
module tb;
    reg clk_in = 0;
    logic rst;
    wire clk_out7_ref;
    wire clk_out7_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (clk_out7_ref !== clk_out7_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk_in = ~clk_in; end

    RefModule ref_i (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref)
    );

    TopModule dut_i (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut)
    );

    initial begin
rst=0; repeat (10) @(posedge clk_in); #1 check(); rst=1;
    repeat (200) begin @(posedge clk_in); #1 check(); @(negedge clk_in); #1 check(); end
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
