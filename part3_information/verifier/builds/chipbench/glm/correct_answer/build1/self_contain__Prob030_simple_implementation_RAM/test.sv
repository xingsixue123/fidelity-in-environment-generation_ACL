`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [3:0] ref_read_data;
    wire [3:0] cand_read_data;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(ref_read_data)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(cand_read_data)
    );

    initial rst_n = 1'b0;
    initial read_en = '0;
    initial write_en = '0;
    initial read_addr = '0;
    initial write_addr = '0;
    initial write_data = '0;

    task automatic randomize_inputs(input integer step);
        begin
            read_en = $urandom & 1;
            write_en = $urandom & 1;
            read_addr = $urandom % (2 ** (7 + 1));
            write_addr = $urandom % (2 ** (7 + 1));
            write_data = $urandom % (2 ** (3 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_read_data !== cand_read_data) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst_n = 1'b1;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
