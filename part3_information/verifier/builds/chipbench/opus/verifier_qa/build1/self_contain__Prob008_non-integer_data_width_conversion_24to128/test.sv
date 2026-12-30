`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_valid_out = 0;
    int errortime_valid_out = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic valid_in;
    logic [23:0] data_in;
    logic valid_out_ref;
    logic valid_out_dut;
    logic [127:0] data_out_ref;
    logic [127:0] data_out_dut;

    task automatic phase(input int n, input int p);
        repeat (n) @(posedge clk) begin valid_in <= (($urandom % 100) < p); data_in <= 24'($urandom); end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut) );

    wire tb_match = (valid_out_ref === (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) && (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(valid_out_ref === (valid_out_ref ^ valid_out_dut ^ valid_out_ref))) begin
            if (errors_valid_out == 0) errortime_valid_out = $time;
            errors_valid_out++;
        end
        if (!(data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (errors_data_out == 0) errortime_data_out = $time;
            errors_data_out++;
        end
    end

    initial begin
        rst_n <= 1'b0; valid_in <= 1'b1; data_in <= 24'($urandom);
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        phase(64, 100);                      // back-to-back inputs
        phase(200, 50);
        phase(200, 85);
        phase(100, 20);
        // asynchronous reset with a partially received group
        phase(7, 100);
        #3 rst_n = 1'b0;
        phase(3, 100);
        #3 rst_n = 1'b1;
        phase(64, 100);
        phase(300, 60);
        phase(5, 100);
        #3 rst_n = 1'b0;
        #4 rst_n = 1'b1;
        phase(200, 70);
        @(posedge clk) valid_in <= 1'b0;
        repeat (2) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", errors_valid_out, errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
