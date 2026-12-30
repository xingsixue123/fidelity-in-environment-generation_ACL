`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_out1 = 0;
    int errortime_out1 = 0;
    int errors_out2 = 0;
    int errortime_out2 = 0;
    int errors_out3 = 0;
    int errortime_out3 = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic d1;
    logic d2;
    logic sel;
    logic out1_ref;
    logic out1_dut;
    logic out2_ref;
    logic out2_dut;
    logic out3_ref;
    logic out3_dut;

    task automatic coins(input int n, input int p1, input int p2, input int ps);
        repeat (n) @(posedge clk) begin
            d1 <= (($urandom % 100) < p1); d2 <= (($urandom % 100) < p2);
            if (($urandom % 100) < ps) sel <= ~sel;
        end
    endtask
    task automatic put(input logic a, input logic b, input logic s);
        @(posedge clk) begin d1 <= a; d2 <= b; sel <= s; end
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

    wire tb_match = (out1_ref === (out1_ref ^ out1_dut ^ out1_ref)) && (out2_ref === (out2_ref ^ out2_dut ^ out2_ref)) && (out3_ref === (out3_ref ^ out3_dut ^ out3_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(out1_ref === (out1_ref ^ out1_dut ^ out1_ref))) begin
            if (errors_out1 == 0) errortime_out1 = $time;
            errors_out1++;
        end
        if (!(out2_ref === (out2_ref ^ out2_dut ^ out2_ref))) begin
            if (errors_out2 == 0) errortime_out2 = $time;
            errors_out2++;
        end
        if (!(out3_ref === (out3_ref ^ out3_dut ^ out3_ref))) begin
            if (errors_out3 == 0) errortime_out3 = $time;
            errors_out3++;
        end
    end

    initial begin
        rst <= 1'b0; d1 <= 1'b0; d2 <= 1'b0; sel <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst = 1'b1;
        // beverage 1 with exact amount (0.5 + 1), then with change (1 + 1)
        put(1, 0, 0); put(0, 1, 0); put(0, 0, 0); put(0, 0, 0);
        put(0, 1, 0); put(0, 1, 0); put(1, 1, 0); put(0, 0, 0);
        // beverage 2: 1 + 1 + 0.5, then 1 + 1 + 1 (change), coins during the dispensing cycle are lost
        put(0, 1, 1); put(0, 1, 1); put(1, 0, 1); put(0, 1, 1); put(0, 0, 1);
        put(0, 1, 1); put(0, 1, 1); put(0, 1, 1); put(0, 0, 1);
        // both coins at once count as 0.5 yuan; sel changing while money is inserted
        put(1, 1, 1); put(1, 1, 1); put(1, 1, 1); put(0, 0, 0); put(0, 0, 1); put(0, 1, 1); put(0, 0, 1);
        put(0, 1, 1); put(0, 1, 1); put(0, 0, 0);
        coins(600, 30, 30, 10);
        coins(300, 60, 60, 30);
        coins(200, 10, 80, 5);
        // asynchronous reset with money inserted
        put(0, 1, 1); put(0, 1, 1);
        #3 rst = 1'b0;
        put(1, 0, 1);
        #3 rst = 1'b1;
        coins(400, 40, 40, 20);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errors_out1, errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errors_out2, errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errors_out3, errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
