`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic read_en,
    output logic write_en,
    output logic [7:0] read_addr,
    output logic [7:0] write_addr,
    output logic [3:0] write_data
);

    task automatic traffic(input int n);
        repeat (n) begin
            @(posedge clk);
            read_en <= ($urandom % 3 != 0);
            write_en <= ($urandom % 2);
            read_addr <= $urandom % 8;
            write_addr <= $urandom % 8;
            write_data <= $urandom;
            if ($urandom % 4 == 0) begin   // same address, both enabled
                logic [7:0] x;
                x = $urandom % 8;
                read_addr <= x; write_addr <= x; read_en <= 1'b1; write_en <= 1'b1;
            end
        end
    endtask

    initial begin

        rst_n <= 1'b0; read_en <= 1'b0; write_en <= 1'b0;
        read_addr <= 8'd0; write_addr <= 8'd0; write_data <= 4'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        // every location reads 0 before it is written
        for (int i = 0; i < 8; i++) begin @(posedge clk); read_en <= 1'b1; read_addr <= i; end
        @(posedge clk); read_en <= 1'b0;
        @(posedge clk); read_en <= 1'b0; read_addr <= 8'd3;      // read_en=0: read_data holds
        // write a few, read back, read-during-write of the same address
        @(posedge clk); write_en <= 1'b1; write_addr <= 8'd2; write_data <= 4'hA;
        @(posedge clk); write_en <= 1'b1; write_addr <= 8'd5; write_data <= 4'h5;
                        read_en <= 1'b1; read_addr <= 8'd2;
        @(posedge clk); write_en <= 1'b1; write_addr <= 8'd2; write_data <= 4'h3;
                        read_en <= 1'b1; read_addr <= 8'd2;    // old contents (A)
        @(posedge clk); write_en <= 1'b0; read_en <= 1'b1; read_addr <= 8'd2;
        @(posedge clk); read_en <= 1'b1; read_addr <= 8'd5;
        @(posedge clk); read_en <= 1'b1; read_addr <= 8'd7;      // still 0
        @(posedge clk); read_en <= 1'b0;
        traffic(400);
        // asynchronous reset: read_data clears at once
        @(posedge clk); read_en <= 1'b0; write_en <= 1'b0;
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        // rewrite every location before reading again
        for (int i = 0; i < 8; i++) begin
            @(posedge clk); read_en <= 1'b0; write_en <= 1'b1; write_addr <= i; write_data <= $urandom;
        end
        @(posedge clk); write_en <= 1'b0;
        traffic(300);
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_read_data;
        int errortime_read_data;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref;
    logic [3:0] read_data_dut;

    wire match_read_data = (read_data_ref === (read_data_ref ^ read_data_dut ^ read_data_ref));
    wire tb_match = match_read_data;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .read_en,
        .write_en,
        .read_addr,
        .write_addr,
        .write_data );

    RefModule good1 (
        .clk,
        .rst_n,
        .read_en,
        .write_en,
        .read_addr,
        .write_addr,
        .write_data,
        .read_data(read_data_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .read_en,
        .write_en,
        .read_addr,
        .write_addr,
        .write_data,
        .read_data(read_data_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_read_data) begin
            if (stats1.errors_read_data == 0) stats1.errortime_read_data = $time;
            stats1.errors_read_data = stats1.errors_read_data + 1'b1;
        end
    end

    final begin
        if (stats1.errors_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", stats1.errors_read_data, stats1.errortime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
