`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic valid_in;
    logic [23:0] data_in;
    wire reg valid_out_ref;
    wire reg valid_out_dut;
    wire reg [127:0] data_out_ref;
    wire reg [127:0] data_out_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (valid_out_ref !== valid_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (data_out_ref !== data_out_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1200) begin
        @(negedge clk); #1; valid_in=$urandom&1; data_in=$urandom; #1 check();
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
