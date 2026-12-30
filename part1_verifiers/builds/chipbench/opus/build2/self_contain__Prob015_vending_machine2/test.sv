`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_out1 = 0; int tb_errtime_out1 = 0; bit tb_en_out1 = 1;
    int tb_err_out2 = 0; int tb_errtime_out2 = 0; bit tb_en_out2 = 1;
    int tb_err_out3 = 0; int tb_errtime_out3 = 0; bit tb_en_out3 = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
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


    task automatic tb_coins(input logic s, input logic [31:0] seq, input int n);  // 2 bits per cycle {d1,d2}
        for (int i = n - 1; i >= 0; i--) @(posedge clk) begin sel <= s; {d1, d2} <= seq[2*i +: 2]; end
    endtask


    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_out1 && $isunknown(out1_ref)) tb_refx++;
        if (tb_en_out1 && (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref))) begin
            if (tb_err_out1 == 0) tb_errtime_out1 = $time;
            tb_err_out1++;
            tb_any = 1'b1;
        end
        if (tb_en_out2 && $isunknown(out2_ref)) tb_refx++;
        if (tb_en_out2 && (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref))) begin
            if (tb_err_out2 == 0) tb_errtime_out2 = $time;
            tb_err_out2++;
            tb_any = 1'b1;
        end
        if (tb_en_out3 && $isunknown(out3_ref)) tb_refx++;
        if (tb_en_out3 && (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref))) begin
            if (tb_err_out3 == 0) tb_errtime_out3 = $time;
            tb_err_out3++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1; d1 = 0; d2 = 0; sel = 0;
        #1 rst = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) begin d1 <= 1; d2 <= 1; end
        #2 rst = 1;
        // beverage 1: 0.5+0.5+0.5 (exact), 1+1 (change), 0.5+1 (exact), coins while dispensing are lost
        tb_coins(0, 8'b10_10_10_00, 4);
        tb_coins(0, 8'b01_01_00_00, 4);
        tb_coins(0, 8'b10_01_01_00, 4);
        tb_coins(0, 6'b11_11_11, 3);         // both high: only d1 counts
        tb_coins(0, 4'b00_00, 2);
        // beverage 2: 1+1+0.5 (exact), 1+1+1 (change), 0.5 x5
        tb_coins(1, 8'b01_01_10_00, 4);
        tb_coins(1, 8'b01_01_01_00, 4);
        tb_coins(1, 12'b10_10_10_10_10_00, 6);
        // switching sel with money inside: 2 yuan inserted for drink 2, then select drink 1
        tb_coins(1, 4'b01_01, 2);
        tb_coins(0, 4'b00_00, 2);
        tb_coins(1, 6'b01_10_00, 3);
        @(posedge clk) sel <= 0;
        @(posedge clk) sel <= 1;
        @(posedge clk) begin sel <= 0; {d1, d2} <= 0; end
        // reset while a drink is being dispensed and with money inside
        tb_coins(0, 4'b01_01, 2);
        #2 rst = 0;
        #4 rst = 1;
        tb_coins(1, 4'b01_01, 2);
        #2 rst = 0;
        @(posedge clk) begin d1 <= 1; d2 <= 0; end
        #3 rst = 1;
        repeat (3000) begin
            @(posedge clk) begin
                d1 <= ($urandom_range(0,3) == 0); d2 <= ($urandom_range(0,3) == 0);
                if ($urandom_range(0,5) == 0) sel <= $urandom;
            end
            if ($urandom_range(0,149) == 0) begin
                #($urandom_range(1,8)) rst = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) begin d1 <= $urandom; d2 <= $urandom; sel <= $urandom; end
                #($urandom_range(1,8)) rst = 1;
            end
        end
        @(posedge clk) begin d1 <= 0; d2 <= 0; end
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", tb_err_out1, tb_errtime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (tb_err_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", tb_err_out2, tb_errtime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (tb_err_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", tb_err_out3, tb_errtime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
