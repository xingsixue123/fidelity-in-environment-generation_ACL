`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_flag = 0; int tb_errtime_flag = 0; bit tb_en_flag = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    logic data;
    wire  flag_ref;
    wire  flag_dut;


    task automatic tb_send(input logic [31:0] bits, input int n);   // MSB first
        for (int i = n - 1; i >= 0; i--) @(posedge clk) data <= bits[i];
    endtask
    // the reset kind is not specified: flag is not compared while rst is low
    always_comb tb_en_flag = rst;


    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_flag && $isunknown(flag_ref)) tb_refx++;
        if (tb_en_flag && (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref))) begin
            if (tb_err_flag == 0) tb_errtime_flag = $time;
            tb_err_flag++;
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
        rst = 1; data = 0;
        #1 rst = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) data <= $urandom;
        #2 rst = 1;
        tb_send(4'b1011, 4);
        tb_send(3'b000, 3);
        tb_send(8'b10110111, 8);        // example of the prompt: detected twice
        tb_send(3'b000, 3);
        tb_send(10'b1011011011, 10);    // chained overlaps
        tb_send(8'b10101011, 8);
        tb_send(8'b11011001, 8);
        tb_send(4'b1001, 4);
        tb_send(4'b1111, 4);
        // reset in the middle of a sequence / while flag is high (held across a clock edge)
        tb_send(3'b101, 3);
        #2 rst = 0;
        @(posedge clk) data <= 1;
        #3 rst = 1;
        tb_send(4'b0110, 4);
        tb_send(4'b1011, 4);
        @(posedge clk) data <= 0;
        #2 rst = 0;
        @(posedge clk) data <= 0;
        #3 rst = 1;
        repeat (500) begin
            if ($urandom_range(0,2) == 0) tb_send(4'b1011, 4);
            else tb_send($urandom, $urandom_range(1,8));
            if ($urandom_range(0,59) == 0) begin
                #($urandom_range(1,8)) rst = 0;
                repeat ($urandom_range(1,2)) @(posedge clk) data <= $urandom;
                #($urandom_range(1,8)) rst = 1;
            end
        end
        repeat (4) @(posedge clk) data <= 0;
        $finish;
    end

    final begin
        if (tb_err_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", tb_err_flag, tb_errtime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
