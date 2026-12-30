`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic read_en,
    output logic write_en,
    output logic [7:0] read_addr,
    output logic [7:0] write_addr,
    output logic [3:0] write_data,
    input wire [3:0] read_data
);
    initial begin
        rst_n <= 0; read_en <= 0; write_en <= 0; read_addr <= 0; write_addr <= 0; write_data <= 0;
        @(posedge clk); #1 rst_n <= 1;
        repeat (1000) @(posedge clk) begin read_en <= $urandom & 1; write_en <= $urandom & 1;
            read_addr <= $urandom; write_addr <= $urandom; write_data <= $urandom; end
        #1;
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
     wire [3:0] read_data_ref;
     wire [3:0] read_data_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (read_data_ref === read_data_dut);
    stimulus_gen stim1 (
        .clk(clk),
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

    always @(posedge clk, negedge clk, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
