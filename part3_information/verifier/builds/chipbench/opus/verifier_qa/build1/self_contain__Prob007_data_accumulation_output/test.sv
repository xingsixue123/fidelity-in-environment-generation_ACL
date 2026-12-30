`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_ready_a = 0;
    int errortime_ready_a = 0;
    int errors_valid_b = 0;
    int errortime_valid_b = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    logic ready_a_ref;
    logic ready_a_dut;
    logic valid_b_ref;
    logic valid_b_dut;
    logic [9:0] data_out_ref;
    logic [9:0] data_out_dut;

    task automatic phase(input int n, input int pa, input int pb);
        repeat (n) @(posedge clk) begin
            valid_a <= (($urandom % 100) < pa); ready_b <= (($urandom % 100) < pb);
            data_in <= ($urandom % 4 == 0) ? 8'hff : 8'($urandom);
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

    wire tb_match = (ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) && (valid_b_ref === (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) && (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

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
        if (!(data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (errors_data_out == 0) errortime_data_out = $time;
            errors_data_out++;
        end
    end

    initial begin
        rst_n <= 1'b0; data_in <= 8'd0; valid_a <= 1'b0; ready_b <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        phase(40, 100, 100);                 // full speed, no bubbles
        phase(30, 100, 0);                   // downstream stalls
        phase(30, 100, 100);
        phase(300, 70, 60);
        phase(200, 100, 30);
        phase(200, 30, 100);
        // asynchronous reset between edges, in the middle of a group and with valid_b pending
        phase(6, 100, 0);
        #3 rst_n = 1'b0;
        phase(2, 100, 100);
        #4 rst_n = 1'b1;
        phase(5, 100, 100);
        #2 rst_n = 1'b0;
        #4 rst_n = 1'b1;
        phase(400, 75, 75);
        phase(50, 100, 100);
        repeat (2) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");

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
