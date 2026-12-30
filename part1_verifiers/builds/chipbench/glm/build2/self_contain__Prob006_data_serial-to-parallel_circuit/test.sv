`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic valid_a;
    logic data_a;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [5:0] data_b_ref;
    wire [5:0] data_b_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (ready_a_ref !== ready_a_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (valid_b_ref !== valid_b_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (data_b_ref !== data_b_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (600) begin
        @(negedge clk); #1; valid_a=$urandom&1; data_a=$urandom&1; #1 check();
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
