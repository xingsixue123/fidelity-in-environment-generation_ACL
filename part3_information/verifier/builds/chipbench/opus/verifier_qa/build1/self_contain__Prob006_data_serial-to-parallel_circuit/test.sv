`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_ready_a = 0;
    int errortime_ready_a = 0;
    int errors_valid_b = 0;
    int errortime_valid_b = 0;
    int errors_data_b = 0;
    int errortime_data_b = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic valid_a;
    logic data_a;
    logic ready_a_ref;
    logic ready_a_dut;
    logic valid_b_ref;
    logic valid_b_dut;
    logic [5:0] data_b_ref;
    logic [5:0] data_b_dut;

    task automatic phase(input int n, input int p);
        repeat (n) @(posedge clk) begin valid_a <= (($urandom % 100) < p); data_a <= $urandom; end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut) );

    wire tb_match = (ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) && (valid_b_ref === (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) && (data_b_ref === (data_b_ref ^ data_b_dut ^ data_b_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref))) begin
            if (errors_ready_a == 0) errortime_ready_a = $time;
            errors_ready_a++;
        end
        if (!(valid_b_ref === (valid_b_ref ^ valid_b_dut ^ valid_b_ref))) begin
            if (errors_valid_b == 0) errortime_valid_b = $time;
            errors_valid_b++;
        end
        if (!(data_b_ref === (data_b_ref ^ data_b_dut ^ data_b_ref))) begin
            if (errors_data_b == 0) errortime_data_b = $time;
            errors_data_b++;
        end
    end

    initial begin
        rst_n <= 1'b0; valid_a <= 1'b1; data_a <= 1'b1;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;                     // valid_a already high: the bit at the first edge is not received
        phase(60, 100);
        phase(400, 60);
        phase(200, 25);
        // asynchronous reset with a partial word
        @(posedge clk) begin valid_a <= 1'b1; data_a <= 1'b1; end
        repeat (3) @(posedge clk) data_a <= $urandom;
        #3 rst_n = 1'b0;
        phase(2, 100);
        #3 rst_n = 1'b1;
        phase(400, 70);
        phase(100, 100);
        @(posedge clk) valid_a <= 1'b0;
        repeat (2) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", errors_data_b, errortime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");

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
