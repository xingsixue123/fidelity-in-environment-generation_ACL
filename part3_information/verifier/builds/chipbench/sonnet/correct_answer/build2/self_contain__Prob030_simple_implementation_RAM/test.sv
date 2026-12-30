`timescale 1ns/1ps
// Testbench: 8x4 RAM, synchronous write, registered read with read enable, async active-low reset.
// Addresses stay inside 0..7 (the prompt does not define out-of-range addresses).
// A location is only read when its value is defined by the prompt: never written since power-up
// (initialised to 0) or written since the last reset (the prompt does not say whether a reset clears the array).
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] rd_ref, rd_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(rd_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(rd_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (rd_ref !== rd_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b re=%b ra=%0d we=%b wa=%0d wd=%h : ref=%h dut=%h",
                                 $time, rst_n, read_en, read_addr, write_en, write_addr, write_data, rd_ref, rd_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'hC0FFEE11;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    // bookkeeping of which locations have a defined value
    reg [7:0] ever_w;
    reg [7:0] w_since;

    task automatic do_reset_bookkeeping;
        begin w_since = 8'd0; end
    endtask

    // apply one cycle of inputs (a read of an undefined location is turned into read_en = 0)
    task automatic drive(input re, input we, input [2:0] ra, input [2:0] wa, input [3:0] wd);
        begin
            read_addr  = {5'd0, ra};
            read_en    = re && (!ever_w[ra] || w_since[ra]);
            write_addr = {5'd0, wa};
            write_data = wd;
            write_en   = we && rst_n;
            if (we && rst_n) begin ever_w[wa] = 1'b1; w_since[wa] = 1'b1; end
            @(posedge clk); #3;
        end
    endtask

    task automatic idle(input integer n);
        repeat (n) drive(1'b0, 1'b0, 3'd0, 3'd0, 4'd0);
    endtask

    integer i, j;
    initial begin
        ever_w = 8'd0; w_since = 8'd0;
        rst_n = 1'b0; read_en = 1'b0; write_en = 1'b0; read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        idle(2);
        rst_n = 1'b1;
        idle(1);
        // power-up contents are zero
        for (i = 0; i < 8; i = i + 1) drive(1'b1, 1'b0, i[2:0], 3'd0, 4'd0);
        idle(2);
        // write all locations with distinct values, read back (read data keeps its value when read_en = 0)
        for (i = 0; i < 8; i = i + 1) drive(1'b0, 1'b1, 3'd0, i[2:0], 4'd1 + i[3:0] * 4'd2);
        for (i = 0; i < 8; i = i + 1) drive(1'b1, 1'b0, i[2:0], 3'd0, 4'hF);
        for (i = 0; i < 8; i = i + 1) begin
            drive(1'b1, 1'b0, i[2:0], 3'd7 - i[2:0], 4'd3);   // read while write_en = 0 with write data present
        end
        // read_en low: address changes must not change read_data
        drive(1'b1, 1'b0, 3'd3, 3'd0, 4'd0);
        drive(1'b0, 1'b0, 3'd5, 3'd0, 4'd0);
        drive(1'b0, 1'b0, 3'd6, 3'd0, 4'd0);
        idle(2);
        // read and write at the same time: different locations, then the same location (old data is read)
        drive(1'b1, 1'b1, 3'd1, 3'd2, 4'hA);
        drive(1'b1, 1'b1, 3'd2, 3'd1, 4'h5);
        drive(1'b1, 1'b1, 3'd2, 3'd2, 4'h9);
        drive(1'b1, 1'b0, 3'd2, 3'd2, 4'h9);
        drive(1'b1, 1'b1, 3'd4, 3'd4, 4'h0);
        drive(1'b1, 1'b1, 3'd4, 3'd4, 4'h6);
        drive(1'b1, 1'b0, 3'd4, 3'd0, 4'h6);
        // write_en low must not write
        drive(1'b0, 1'b0, 3'd0, 3'd6, 4'h2);
        drive(1'b1, 1'b0, 3'd6, 3'd6, 4'h2);
        drive(1'b1, 1'b0, 3'd6, 3'd6, 4'h2);
        // back-to-back writes to the same location
        drive(1'b0, 1'b1, 3'd0, 3'd7, 4'h1);
        drive(1'b0, 1'b1, 3'd0, 3'd7, 4'h2);
        drive(1'b1, 1'b0, 3'd7, 3'd0, 4'h0);
        idle(2);
        // asynchronous reset in the middle of a cycle: read_data clears at once
        for (i = 0; i < 6; i = i + 1) begin
            drive(1'b0, 1'b1, 3'd0, i[2:0], 4'hC);
            drive(1'b1, 1'b0, i[2:0], 3'd0, 4'h0);
            rst_n = 1'b0; do_reset_bookkeeping;
            drive(1'b1, 1'b0, i[2:0], 3'd0, 4'h0);
            drive(1'b0, 1'b0, 3'd0, 3'd0, 4'h0);
            rst_n = 1'b1;
            drive(1'b0, 1'b1, 3'd0, i[2:0], 4'h5 + i[3:0]);
            drive(1'b1, 1'b0, i[2:0], 3'd0, 4'h0);
            idle(2);
        end
        // reset pulse without clock edge: read_data cleared (asynchronously)
        for (i = 0; i < 4; i = i + 1) begin
            drive(1'b0, 1'b1, 3'd0, i[2:0], 4'hE);
            drive(1'b1, 1'b0, i[2:0], 3'd0, 4'h0);
            rst_n = 1'b0; #1; rst_n = 1'b1; do_reset_bookkeeping;
            idle(1);
            drive(1'b0, 1'b1, 3'd0, i[2:0], 4'h3);
            drive(1'b1, 1'b0, i[2:0], 3'd0, 4'h0);
            idle(1);
        end
        // random section
        for (j = 0; j < 4000; j = j + 1) begin
            rnd;
            if (rs[31:24] == 8'd0) begin rst_n = 1'b0; do_reset_bookkeeping; end
            else if (!rst_n && rs[23:21] != 3'd0) rst_n = 1'b1;
            drive(rs[3], rs[4] | rs[5], rs[10:8], rs[14:12], rs[19:16]);
        end
        rst_n = 1'b1;
        idle(3);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
