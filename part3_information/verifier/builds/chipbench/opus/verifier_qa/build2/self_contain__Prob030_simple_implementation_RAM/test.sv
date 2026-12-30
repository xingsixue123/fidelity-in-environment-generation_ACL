`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    wire [3:0] read_data_ref;
    wire [3:0] read_data_dut;

    task automatic traffic(input int n, input int pr, input int pw);
        repeat (n) @(posedge clk) begin
            read_en  <= ($urandom_range(0, 99) < pr);
            write_en <= ($urandom_range(0, 99) < pw);
            read_addr  <= $urandom_range(0, 7);
            write_addr <= $urandom_range(0, 7);
            write_data <= $urandom;
            if ($urandom_range(0, 4) == 0) begin   // same address on both ports
                logic [7:0] ad;
                ad = $urandom_range(0, 7);
                read_addr <= ad; write_addr <= ad; read_en <= 1; write_en <= 1;
            end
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

    int clocks = 0;
    int errors = 0;
    int errors_read_data = 0;
    int errortime_read_data = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref)) begin
            if (errors_read_data == 0) errortime_read_data = $time;
            errors_read_data++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;
        // start-up contents are 0
        for (int i = 0; i < 8; i++) @(posedge clk) begin read_en <= 1; read_addr <= i; end
        // read_en low: read_data holds
        @(posedge clk) begin read_en <= 0; read_addr <= 3; end
        repeat (2) @(posedge clk);
        // write everything, read back, same-address read during write returns the old data
        for (int i = 0; i < 8; i++) @(posedge clk) begin write_en <= 1; write_addr <= i; write_data <= $urandom; read_en <= 1; read_addr <= i; end
        @(posedge clk) write_en <= 0;
        for (int i = 0; i < 8; i++) @(posedge clk) begin read_en <= 1; read_addr <= 7 - i; end
        traffic(400, 60, 60);
        traffic(200, 30, 90);
        traffic(200, 90, 20);
        // asynchronous reset clears read_data at once
        @(posedge clk) begin read_en <= 1; write_en <= 0; read_addr <= $urandom_range(0, 7); end
        @(posedge clk) begin read_en <= 0; end
        #2 rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); #2 rst_n = 1;
        // rewrite every location before reading again
        for (int i = 0; i < 8; i++) @(posedge clk) begin write_en <= 1; write_addr <= i; write_data <= $urandom; read_en <= 0; end
        @(posedge clk) write_en <= 0;
        traffic(300, 60, 60);
        @(posedge clk) begin read_en <= 0; write_en <= 0; end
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
