`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst;
    logic d1;
    logic d2;
    logic sel;
    wire reg out1_ref;
    wire reg out1_dut;
    wire reg out2_ref;
    wire reg out2_dut;
    wire reg out3_ref;
    wire reg out3_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (out1_ref !== out1_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (out2_ref !== out2_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (out3_ref !== out3_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut)
    );

    initial begin
rst=0; repeat (3) @(posedge clk); #1 check(); rst=1;
    repeat (2000) begin
        @(negedge clk); #1; d1=$urandom&1; d2=$urandom&1; sel=$urandom&1; #1 check();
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
