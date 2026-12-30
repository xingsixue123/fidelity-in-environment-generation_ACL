`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic read_en,
    output logic write_en,
    output logic [7:0] read_addr,
    output logic [7:0] write_addr,
    output logic [3:0] write_data
);
    initial begin
        read_en = 1'b0;
        write_en = 1'b0;
        read_addr = 8'b0;
        write_addr = 8'b0;
        write_data = 4'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            read_en = $urandom_range(0, 1);
            write_en = $urandom_range(0, 1);
            read_addr = $urandom_range(0, 255);
            write_addr = $urandom_range(0, 255);
            write_data = $urandom_range(0, 15);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            read_en = $urandom_range(0, 1);
            write_en = $urandom_range(0, 1);
            read_addr = $urandom_range(0, 255);
            write_addr = $urandom_range(0, 255);
            write_data = $urandom_range(0, 15);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data;
    logic [3:0] read_data_ref;
    logic [3:0] read_data_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(read_data_ref === read_data_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
