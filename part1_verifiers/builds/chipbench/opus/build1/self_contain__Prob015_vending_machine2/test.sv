`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic d1;
    logic d2;
    logic sel;
    wire  out1_ref;
    wire  out1_dut;
    wire  out2_ref;
    wire  out2_dut;
    wire  out3_ref;
    wire  out3_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_out1 = 0, errt_out1 = 0;
    integer err_out2 = 0, errt_out2 = 0;
    integer err_out3 = 0, errt_out3 = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref)) begin   // reference X bits = don't care
                if (err_out1 == 0) errt_out1 = $time;
                err_out1 = err_out1 + 1;
                bad = 1'b1;
            end
            if (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref)) begin   // reference X bits = don't care
                if (err_out2 == 0) errt_out2 = $time;
                err_out2 = err_out2 + 1;
                bad = 1'b1;
            end
            if (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref)) begin   // reference X bits = don't care
                if (err_out3 == 0) errt_out3 = $time;
                err_out3 = err_out3 + 1;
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
        rst = 1'b0; d1 = 0; d2 = 0; sel = 0;
        repeat (3) @(negedge clk);
        rst = 1'b1;
        // beverage 1 with three 0.5 coins, with 1+0.5, with 1+1 (change)
        @(negedge clk); d1 = 1; @(negedge clk); @(negedge clk); @(negedge clk); d1 = 0; repeat (2) @(negedge clk);
        @(negedge clk); d2 = 1; @(negedge clk); d2 = 0; d1 = 1; @(negedge clk); d1 = 0; repeat (2) @(negedge clk);
        @(negedge clk); d2 = 1; @(negedge clk); @(negedge clk); d2 = 0; repeat (2) @(negedge clk);
        // beverage 2: 1+1+0.5, 1+1+1 (change), coins kept high through the dispensing cycle
        sel = 1;
        @(negedge clk); d2 = 1; @(negedge clk); @(negedge clk); d2 = 0; d1 = 1; @(negedge clk); d1 = 0; repeat (2) @(negedge clk);
        @(negedge clk); d2 = 1; repeat (6) @(negedge clk); d2 = 0; repeat (2) @(negedge clk);
        // both coins high: only d1 counts
        @(negedge clk); d1 = 1; d2 = 1; repeat (8) @(negedge clk); d1 = 0; d2 = 0; repeat (2) @(negedge clk);
        // switching sel while money is held (combinational outputs)
        @(negedge clk); d2 = 1; @(negedge clk); @(negedge clk); d2 = 0; sel = 1; @(negedge clk); sel = 0; @(negedge clk);
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            d1 = ($urandom % 3 == 0); d2 = ($urandom % 3 == 0);
            if ($urandom % 6 == 0) sel = ~sel;
            if (k % 600 == 599) tb_reset_pulse(1 + $urandom % 2);
        end
        @(negedge clk); d1 = 0; d2 = 0; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", err_out1, errt_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (err_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", err_out2, errt_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (err_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", err_out3, errt_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
