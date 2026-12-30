`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic data;
    wire match_ref;
    wire match_dut;
    wire not_match_ref;
    wire not_match_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (match_ref !== match_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (not_match_ref !== not_match_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1200) begin
        @(negedge clk); #1; data=$urandom&1; #1 check(); @(posedge clk); #1 check();
    end
    data=0; @(posedge clk); data=1; @(posedge clk); data=1; @(posedge clk); data=1; @(posedge clk); data=1; @(posedge clk); data=0; @(posedge clk); data=0; @(posedge clk); #1 check();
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
