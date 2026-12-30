`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    logic [3:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(refv));
    TopModule d(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // startup locations must read 0
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); read_en <= 1; read_addr <= i; write_en <= 0;
        end
        @(posedge clk); read_en <= 0;
        // write every location
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); write_en <= 1; write_addr <= i; write_data <= i + 1;
        end
        @(posedge clk); write_en <= 0;
        // read back
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); read_en <= 1; read_addr <= i;
        end
        @(posedge clk); read_en <= 0;
        // simultaneous read/write same address returns old contents
        @(posedge clk); write_en <= 1; write_addr <= 3; write_data <= 4'hF; read_en <= 1; read_addr <= 3;
        @(posedge clk); write_en <= 0; read_en <= 1; read_addr <= 3;
        @(posedge clk); read_en <= 0;
        repeat (600) begin
            @(posedge clk);
            read_en <= $urandom;
            write_en <= $urandom;
            read_addr <= $urandom_range(0,7);
            write_addr <= $urandom_range(0,7);
            write_data <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // only read_data reset is checked; rewrite before checking contents
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); write_en <= 1; write_addr <= i; write_data <= ~i[3:0]; read_en <= 0;
        end
        @(posedge clk); write_en <= 0;
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); read_en <= 1; read_addr <= i;
        end
        @(posedge clk); read_en <= 0;
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
