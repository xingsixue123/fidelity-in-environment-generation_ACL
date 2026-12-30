`timescale 1ns/1ps
// Testbench: 8x4 RAM with synchronous read, async active-low reset (clears read_data).
// Not checked (unspecified): addresses >= 8; read of the address being written in the same cycle; contents of
// memory locations that were not written since the latest reset (reset may or may not clear the array).
// Checked: power-up contents are 0 (first reset period), read latency of one clock, read_data hold when
// read_en=0, read_data cleared asynchronously (mid-cycle) by reset, write enables, all 8 locations.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] rd_ref, rd_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (rd_ref !== rd_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b re=%b we=%b ra=%0d wa=%0d wd=%h exp=%h got=%h",
                                 $time, rst_n, read_en, write_en, read_addr, write_addr, write_data, rd_ref, rd_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    // locations whose content is certain (written since the last reset, or power-up zero before any reset event)
    reg [7:0] known;

    // reset pulse; enables forced low around it; contents of the array become "unknown"
    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            read_en = 1'b0; write_en = 1'b0;
            @(posedge clk);
            #off;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
            known = 8'h00;
            cyc(1);
        end
    endtask

    // one cycle of operation; re/we requests are adjusted so that no unspecified situation arises
    task op(input re, input we, input [2:0] ra, input [2:0] wa, input [3:0] wd);
        reg [2:0] r;
        reg       ren;
        integer   j, tries;
        begin
            ren = re;
            r   = ra;
            // pick a known address for the read
            if (ren) begin
                tries = 0;
                while (tries < 8 && (!known[r] || (we && r == wa))) begin
                    r = r + 3'd1;
                    tries = tries + 1;
                end
                if (!known[r] || (we && r == wa)) ren = 1'b0;
            end
            read_en    = ren;
            read_addr  = {5'd0, r};
            write_en   = we;
            write_addr = {5'd0, wa};
            write_data = wd;
            if (we) known[wa] = 1'b1;     // takes effect at the coming edge; reads at that edge never target it
            cyc(1);
        end
    endtask

    integer i, k;
    reg [31:0] lfsr;
    initial begin
        rst_n = 1'b0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        lfsr  = 32'h0030_F00D;
        known = 8'hFF;                   // power-up contents (all zero) are specified
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        cyc(2);
        // power-up contents: read all locations (and the same location twice, hold when read_en=0)
        for (k = 0; k < 8; k = k + 1) op(1, 0, k[2:0], 0, 0);
        op(0, 0, 0, 0, 0); op(0, 0, 0, 0, 0);
        // write every location with a distinct value, reading back after every write
        for (k = 0; k < 8; k = k + 1) op(0, 1, 0, k[2:0], 4'hF - k[3:0]);
        for (k = 0; k < 8; k = k + 1) op(1, 0, k[2:0], 0, 0);
        // read_en low must hold the previous output while other addresses are being read-addressed / written
        op(1, 0, 3'd2, 0, 0);
        for (k = 0; k < 6; k = k + 1) begin
            read_addr = 8'd5 + k; read_en = 1'b0; write_en = 1'b0; cyc(1);   // addressed but not enabled
        end
        op(0, 1, 0, 3'd2, 4'h9);               // overwrite while read_en low: read_data must still hold
        cyc(2);
        op(1, 0, 3'd2, 0, 0);
        // simultaneous read and write of different locations
        for (k = 0; k < 8; k = k + 1) op(1, 1, k[2:0], k[2:0] + 3'd3, k[3:0] + 4'd1);
        // writes with write_en low must not change memory
        for (k = 0; k < 8; k = k + 1) begin
            write_en = 1'b0; write_addr = k; write_data = 4'hA; read_en = 1'b0; cyc(1);
        end
        for (k = 0; k < 8; k = k + 1) op(1, 0, k[2:0], 0, 0);
        // back-to-back reads of changing addresses (1-cycle latency visible)
        for (k = 0; k < 24; k = k + 1) op(1, 0, k[2:0] * 3'd3, 0, 0);
        // reset in the middle: read_data -> 0 asynchronously, even when mem content is non-zero
        op(1, 0, 3'd1, 0, 0);
        rst_pulse(3, 14);
        op(1, 1, 3'd0, 3'd0, 4'h6);            // read of unwritten location is masked by op() (known=0): no read
        op(0, 1, 0, 3'd4, 4'h7);
        op(1, 0, 3'd4, 0, 0);
        rst_pulse(6, 25);
        op(0, 1, 0, 3'd7, 4'hC);
        op(1, 0, 3'd7, 0, 0);
        cyc(1);
        // reset pulses without a clock edge, at various offsets, right after a read that produced non-zero data
        for (k = 0; k < 8; k = k + 1) begin
            op(0, 1, 0, 3'd3, 4'h5 + k[3:0]);
            op(1, 0, 3'd3, 0, 0);
            read_en = 1'b0;
            #(1 + (k % 3));
            rst_n = 1'b0;
            #3;
            rst_n = 1'b1;
            known = 8'h00;
            cyc(2);
        end
        // random stress, with occasional async resets
        for (i = 0; i < 6000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            if (lfsr[24:14] == 0) begin
                rst_pulse(1 + (lfsr[27:25] % 8), 1 + (lfsr[31:28] % 9) + (lfsr[13] ? 10 : 0));
            end else begin
                op((lfsr[2:0] < 5), (lfsr[5:3] < 4), lfsr[10:8], lfsr[13:11] ^ lfsr[7:5], lfsr[19:16]);
            end
        end
        cyc(5);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
