`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire  [3:0] gray_out_ref;
    wire  [3:0] gray_out_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_gray_out = 0, errt_gray_out = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (gray_out_ref !== (gray_out_ref ^ gray_out_dut ^ gray_out_ref)) begin   // reference X bits = don't care
                if (err_gray_out == 0) errt_gray_out = $time;
                err_gray_out = err_gray_out + 1;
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
        rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (80) @(negedge clk);          // more than one full 16-value cycle (32 clocks)
        for (k = 0; k < 8; k = k + 1) begin
            tb_reset_pulse(1 + $urandom % 3);
            repeat (3 + $urandom % 40) @(negedge clk);
        end
        @(posedge clk); #4 rst_n = 0; #7 rst_n = 1;   // short asynchronous pulse
        repeat (40) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", err_gray_out, errt_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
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
