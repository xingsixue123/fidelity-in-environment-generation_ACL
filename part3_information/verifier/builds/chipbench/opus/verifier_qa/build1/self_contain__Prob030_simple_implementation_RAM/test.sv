`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_read_data = 0;
    int errortime_read_data = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref;
    logic [3:0] read_data_dut;

    task automatic op(input logic re, input logic [2:0] ra, input logic we, input logic [2:0] wa, input logic [3:0] wd);
        @(posedge clk) begin
            read_en <= re; read_addr <= {5'd0, ra}; write_en <= we; write_addr <= {5'd0, wa}; write_data <= wd;
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut) );

    wire tb_match = (read_data_ref === (read_data_ref ^ read_data_dut ^ read_data_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(read_data_ref === (read_data_ref ^ read_data_dut ^ read_data_ref))) begin
            if (errors_read_data == 0) errortime_read_data = $time;
            errors_read_data++;
        end
    end

    initial begin
        rst_n <= 1'b0; read_en <= 1'b0; write_en <= 1'b0; read_addr <= 8'd0; write_addr <= 8'd0; write_data <= 4'd0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        // initial contents are 0
        for (int i = 0; i < 8; i++) op(1, i, 0, 0, 0);
        // writes, then reads; read_en low holds the last value
        for (int i = 0; i < 8; i++) op(0, 0, 1, i, 4'(i * 3 + 1));
        for (int i = 7; i >= 0; i--) op(1, i, 0, 0, 0);
        op(0, 3, 0, 0, 0); op(0, 5, 1, 2, 4'hf);
        // read and write of the same address in the same cycle returns the old data
        op(1, 2, 1, 2, 4'h5); op(1, 2, 0, 0, 0); op(1, 6, 1, 6, 4'ha); op(1, 6, 1, 6, 4'hb); op(1, 6, 0, 0, 0);
        repeat (600) op($urandom % 3 != 0, $urandom, $urandom % 2, $urandom, $urandom);
        repeat (200) begin
            logic [2:0] a;
            a = $urandom;
            op(1, a, 1, a, $urandom);
        end
        // asynchronous reset clears read_data; every location is rewritten before reads resume
        op(0, 0, 0, 0, 0);
        #3 rst_n = 1'b0;
        op(0, 0, 0, 0, 0);
        #3 rst_n = 1'b1;
        for (int i = 0; i < 8; i++) op(0, 0, 1, i, $urandom);
        repeat (400) op($urandom % 3 != 0, $urandom, $urandom % 2, $urandom, $urandom);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", errors_read_data, errortime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");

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
