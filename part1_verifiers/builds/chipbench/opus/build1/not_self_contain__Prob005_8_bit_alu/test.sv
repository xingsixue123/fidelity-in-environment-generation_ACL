`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire  [7:0] out_c_ref;
    wire  [7:0] out_c_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_out_c = 0, errt_out_c = 0;

    RefModule  good1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref) );

    TopModule  top_module1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin   // reference X bits = don't care
                if (err_out_c == 0) errt_out_c = $time;
                err_out_c = err_out_c + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        in_A = 0; in_B = 0; in_operation = 0;
        for (i = 0; i < 4; i = i + 1) begin
            // corner operands for each operation
            @(negedge clk); in_operation = i; in_A = 8'h00; in_B = 8'h00;
            @(negedge clk); in_A = 8'hFF; in_B = 8'hFF;
            @(negedge clk); in_A = 8'hFF; in_B = 8'h01;
            @(negedge clk); in_A = 8'h00; in_B = 8'hFF;
            @(negedge clk); in_A = 8'h80; in_B = 8'h80;
            @(negedge clk); in_A = 8'h7F; in_B = 8'h01;
            @(negedge clk); in_A = 8'hAC; in_B = 8'h3A;
            @(negedge clk); in_A = 8'h3A; in_B = 8'hAC;
        end
        repeat (4000) begin
            @(negedge clk);
            in_A = $urandom; in_B = $urandom; in_operation = $urandom;
            if ($urandom % 8 == 0) in_B = in_A;
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", err_out_c, errt_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
