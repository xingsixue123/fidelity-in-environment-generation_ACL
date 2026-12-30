`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    wire reg [5:0] second_ref;
    wire reg [5:0] second_dut;
    wire reg [5:0] minute_ref;
    wire reg [5:0] minute_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (second_ref !== second_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (minute_ref !== minute_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (500) begin @(posedge clk); #1 check(); end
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
