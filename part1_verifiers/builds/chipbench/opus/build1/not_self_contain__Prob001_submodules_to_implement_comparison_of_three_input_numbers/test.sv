`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    wire  [7:0] d_ref;
    wire  [7:0] d_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_d = 0, errt_d = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin   // reference X bits = don't care
                if (err_d == 0) errt_d = $time;
                err_d = err_d + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; a = 0; b = 0; c = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; a = 8'd9; b = 8'd5; c = 8'd7;
        @(negedge clk); a = 8'd1; b = 8'd2; c = 8'd0;
        @(negedge clk); a = 8'd255; b = 8'd255; c = 8'd255;
        @(negedge clk); a = 8'd3; b = 8'd200; c = 8'd100;
        @(negedge clk); a = 8'd200; b = 8'd3; c = 8'd100;
        @(negedge clk); a = 8'd200; b = 8'd100; c = 8'd3;
        @(negedge clk); a = 8'd128; b = 8'd127; c = 8'd129;
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            a = $urandom; b = $urandom; c = $urandom;
            case ($urandom % 6) 0: b = a; 1: c = a; 2: c = b; default: ; endcase
            if (k % 500 == 499) tb_reset_pulse(1 + $urandom % 3);
        end
        repeat (4) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", err_d, errt_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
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
