`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic data;
    wire  flag_ref;
    wire  flag_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_flag = 0, errt_flag = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin   // reference X bits = don't care
                if (err_flag == 0) errt_flag = $time;
                err_flag = err_flag + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst = 1'b0; data = 1'b0;
        repeat (3) @(negedge clk);
        rst = 1'b1;
        repeat (6) begin @(negedge clk); data = 1; end      // S0..S4,S1,...
        repeat (3) begin @(negedge clk); data = 0; end
        for (k = 0; k < 2000; k = k + 1) begin
            @(negedge clk);
            data = ((k / 250) % 2) ? ($urandom % 4 != 0) : $urandom;
            if (k % 300 == 299) tb_reset_pulse(1 + $urandom % 2);
        end
        // reset while in S4
        while (flag_ref !== 1'b1) begin @(negedge clk); data = 1; end
        @(posedge clk); #2 rst = 0; @(negedge clk); @(negedge clk); rst = 1;
        repeat (10) begin @(negedge clk); data = $urandom; end
        #1 $finish;
    end

    final begin
        if (err_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", err_flag, errt_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
