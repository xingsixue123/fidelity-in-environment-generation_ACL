`timescale 1 ps/1 ps

// 8x4 dual-port RAM with registered read.  Clock period 10; inputs change right
// after posedges; read_data compared at every negedge and 1 unit before every posedge (ref X bits = don't care).
// Stimulus: read of every (unwritten, must be 0) address after reset, write and
// read back of every address, simultaneous read/write of the same address (old
// data), read_en=0 hold, random traffic (mostly addresses 0..7, some 8..255),
// asynchronous resets asserted between a posedge and the next negedge (read_data
// must be 0 at once) and short rst_n pulses.  write_en is 0 whenever rst_n rises.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    wire  [3:0] read_data_ref, read_data_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
        .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
        .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    end

    task automatic cyc(input logic re, input logic [7:0] ra, input logic we, input logic [7:0] wa, input logic [3:0] wd);
        @(posedge clk) begin
            read_en <= re; read_addr <= ra; write_en <= we; write_addr <= wa; write_data <= wd;
        end
    endtask

    function automatic logic [7:0] raddr();
        return ($urandom_range(0, 9) == 0) ? $urandom_range(8, 255) : $urandom_range(0, 7);
    endfunction

    task automatic rnd_cyc();
        cyc($urandom_range(0, 3) != 0, raddr(), $urandom_range(0, 1), raddr(), $urandom);
    endtask

    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) rnd_cyc();
        cyc($urandom, raddr(), 1'b0, raddr(), $urandom);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        cyc($urandom, raddr(), 1'b0, raddr(), $urandom);
        @(negedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        repeat (2) cyc(0, 0, 0, 0, 0);
        @(negedge clk); #2 rst_n = 1'b1;
        // all locations read 0 before being written
        for (int a = 0; a < 8; a++) cyc(1, a, 0, 0, 4'hF);
        for (int a = 7; a >= 0; a--) cyc(1, a, 0, 0, 4'hF);
        cyc(0, 0, 0, 0, 0);
        // write every location, then read back
        for (int a = 0; a < 8; a++) cyc(0, 0, 1, a, 4'd15 - a);
        for (int a = 0; a < 8; a++) cyc(1, a, 0, 0, 0);
        // read_en low: read_data holds
        repeat (4) cyc(0, $urandom_range(0, 7), 0, 0, 0);
        // simultaneous read and write, same address (old data), then read again
        for (int a = 0; a < 8; a++) begin
            cyc(1, a, 1, a, 4'd3 + a);
            cyc(1, a, 0, 0, 0);
        end
        // write while read_en low, read later
        for (int a = 0; a < 8; a++) cyc(0, a, 1, a, $urandom);
        for (int a = 0; a < 8; a++) cyc(1, a, 1, (a + 3) % 8, $urandom);
        for (int a = 0; a < 8; a++) cyc(1, a, 0, 0, 0);
        // asynchronous reset, read_data must clear immediately
        async_reset(2);
        for (int a = 0; a < 8; a++) cyc(1, a, 1, a, a + 1);
        for (int a = 0; a < 8; a++) cyc(1, a, 0, 0, 0);
        short_pulse();
        for (int a = 0; a < 8; a++) cyc(1, a, 1, a, $urandom);
        for (int a = 0; a < 8; a++) cyc(1, a, 0, 0, 0);
        // random traffic
        repeat (3000) begin
            int r;
            r = $urandom_range(0, 299);
            if (r == 0) async_reset($urandom_range(0, 3));
            else if (r == 1) short_pulse();
            else rnd_cyc();
        end
        cyc(0, 0, 0, 0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
