`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_remain = 0;
    int errortime_remain = 0;
    int errors_yellow = 0;
    int errortime_yellow = 0;
    int errors_red = 0;
    int errortime_red = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    logic [9:0] remain_ref;
    logic [9:0] remain_dut;
    logic yellow_ref;
    logic yellow_dut;
    logic red_ref;
    logic red_dut;

    task automatic play(input int n, input int pset, input int pboost, input int maxmoney);
        repeat (n) @(posedge clk) begin
            set <= (($urandom % 100) < pset);
            boost <= (($urandom % 100) < pboost);
            money <= 10'($urandom % (maxmoney + 1));
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

    wire tb_match = (remain_ref === (remain_ref ^ remain_dut ^ remain_ref)) && (yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref)) && (red_ref === (red_ref ^ red_dut ^ red_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(remain_ref === (remain_ref ^ remain_dut ^ remain_ref))) begin
            if (errors_remain == 0) errortime_remain = $time;
            errors_remain++;
        end
        if (!(yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
            if (errors_yellow == 0) errortime_yellow = $time;
            errors_yellow++;
        end
        if (!(red_ref === (red_ref ^ red_dut ^ red_ref))) begin
            if (errors_red == 0) errortime_red = $time;
            errors_red++;
        end
    end

    initial begin
        rst_n <= 1'b0; money <= 10'd0; set <= 1'b0; boost <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (3) @(posedge clk);                         // empty, normal mode
        @(posedge clk) boost <= 1'b1;                      // empty, boost mode
        @(posedge clk) begin set <= 1'b1; money <= 10'd15; boost <= 1'b0; end
        @(posedge clk) set <= 1'b0;
        repeat (16) @(posedge clk);                        // drain to 0 in normal mode
        @(posedge clk) begin set <= 1'b1; money <= 10'd13; end
        @(posedge clk) begin set <= 1'b0; boost <= 1'b1; end
        repeat (9) @(posedge clk);                         // boost drain, remain 1 left
        @(posedge clk) boost <= 1'b0;
        repeat (3) @(posedge clk);
        @(posedge clk) begin set <= 1'b1; money <= 10'd1000; boost <= 1'b1; end   // charge while boost
        @(posedge clk) begin set <= 1'b1; money <= 10'd100; end                   // wraps modulo 1024
        @(posedge clk) set <= 1'b0;
        play(300, 5, 50, 40);
        play(300, 10, 30, 1023);
        play(300, 2, 70, 20);
        // asynchronous reset
        @(posedge clk) begin set <= 1'b1; money <= 10'd5; end
        #3 rst_n = 1'b0;
        @(posedge clk) set <= 1'b0;
        #3 rst_n = 1'b1;
        play(400, 8, 50, 30);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errors_remain, errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");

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
