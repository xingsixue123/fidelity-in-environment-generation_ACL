`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic       read_en,
    output logic       write_en,
    output logic [7:0] read_addr,
    output logic [7:0] write_addr,
    output logic [3:0] write_data
);
    // Clock: rising edges at 5+10k, falling edges at 10k; samples at edge-1.
    // Data inputs change at posedge+2. rst_n changes at posedge+{1,2,3,6,7,8}:
    // never on a clock edge and never at a sample point.
    // Enabled addresses are always 0..7; an address whose enable is low is random
    // over the full 8 bits. write_en is kept low from before a reset is asserted
    // until after it is released (writes during reset are not specified).

    // inputs for the next rising edge
    task automatic cyc(input logic re, input logic [7:0] ra, input logic we, input logic [7:0] wa, input logic [3:0] wd);
        @(posedge clk);
        #2;
        read_en = re; read_addr = re ? {5'd0, ra[2:0]} : ra;
        write_en = we; write_addr = we ? {5'd0, wa[2:0]} : wa;
        write_data = wd;
    endtask
    task automatic rd(input logic [2:0] a);  cyc(1'b1, a, 1'b0, $urandom, $urandom); endtask
    task automatic wr(input logic [2:0] a, input logic [3:0] d); cyc(1'b0, $urandom, 1'b1, a, d); endtask
    task automatic idle();                   cyc(1'b0, $urandom, 1'b0, $urandom, $urandom); endtask

    // async reset pulse with no rising edge while low; call right after cyc() (posedge+2)
    task automatic short_reset();
        #1 rst_n = 1'b0;                          // posedge+3
        #($urandom_range(3, 5)) rst_n = 1'b1;     // posedge+6..8
    endtask
    // reset held over n rising edges; call right after cyc() (posedge+2)
    task automatic long_reset(input int n);
        #($urandom_range(4, 6)) rst_n = 1'b0;     // posedge+6..8
        repeat (n) @(posedge clk);
        #($urandom_range(1, 3)) rst_n = 1'b1;     // posedge+1..3
    endtask

    int i, k;
    initial begin
        rst_n = 1'b1;               // power-up: read_data undefined until the first reset
        read_en = 1'b0; write_en = 1'b0; read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #10 read_en = 1'b1; read_addr = 8'd5;   // read requests during reset: read_data stays 0
        #10 read_addr = 8'd2;
        #11 rst_n = 1'b1;           // released at t=33 after 3 rising edges (5, 15, 25)
        // initial contents: every address reads 0000 before any write (also odd ones)
        for (i = 0; i < 8; i++) rd(i);
        rd(7); rd(0);
        idle(); idle();
        // write distinct values everywhere, read them back (incl. back-to-back reads)
        for (i = 0; i < 8; i++) wr(i, 4'hF - i);
        for (i = 7; i >= 0; i--) rd(i);
        // read_en low: read_data holds while read_addr changes
        rd(3);
        repeat (6) idle();
        // hold must also survive a write to the address that was read
        cyc(1'b0, 8'd3, 1'b1, 8'd3, 4'h1);
        repeat (2) idle();
        rd(3);
        // simultaneous read and write, different addresses
        for (i = 0; i < 8; i++) cyc(1'b1, i, 1'b1, (i + 3) % 8, i + 4'h5);
        // simultaneous read and write of the same address: read returns the old contents
        for (i = 0; i < 8; i++) cyc(1'b1, i, 1'b1, i, 4'hA ^ i);
        for (i = 0; i < 8; i++) cyc(1'b1, i, 1'b1, i, 4'h3 + i);   // back-to-back
        for (i = 0; i < 8; i++) rd(i);
        // back-to-back writes to one address, last one wins; read every cycle
        cyc(1'b1, 8'd6, 1'b1, 8'd6, 4'h1);
        cyc(1'b1, 8'd6, 1'b1, 8'd6, 4'h2);
        cyc(1'b1, 8'd6, 1'b1, 8'd6, 4'h4);
        cyc(1'b1, 8'd6, 1'b0, 8'd6, 4'h8);
        rd(6);
        // write 0000 and 1111 data patterns
        for (i = 0; i < 8; i++) wr(i, (i % 2) ? 4'hF : 4'h0);
        for (i = 0; i < 8; i++) rd(i);
        // async reset pulse between two edges with a read pending: read_data -> 0 at once
        rd(1);
        cyc(1'b1, 8'd1, 1'b0, 8'd0, 4'd0);
        short_reset();
        rd(1);                      // cleared or kept: both accepted for non-zero contents
        rd(0);                      // zero locations must still read 0
        rd(2);
        idle();
        // reset held over rising edges with read_en high
        for (i = 0; i < 8; i++) wr(i, 4'h9 - i);
        cyc(1'b1, 8'd4, 1'b0, 8'd0, 4'd0);
        long_reset(3);
        idle();
        for (i = 0; i < 8; i++) wr(i, i + 4'h2);   // rewrite after reset -> checked again
        for (i = 0; i < 8; i++) rd(i);
        // random operation with occasional resets
        for (k = 0; k < 2500; k++) begin
            cyc($urandom_range(0, 9) < 6, $urandom, $urandom_range(0, 1), $urandom, $urandom);
            if ($urandom_range(0, 99) == 0) begin
                cyc($urandom_range(0, 1), $urandom, 1'b0, $urandom, $urandom);
                if ($urandom_range(0, 1)) short_reset();
                else long_reset($urandom_range(1, 3));
                // rewrite everything after a reset so that all locations are checked again
                if ($urandom_range(0, 1)) for (i = 0; i < 8; i++) wr(i, $urandom);
            end
        end
        repeat (3) idle();
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_read_data = 0, errortime_read_data = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic       read_en;
    logic       write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref, read_data_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                   .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data),
                     .read_data(read_data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                           .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data),
                           .read_data(read_data_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref)) begin
                if (errors_read_data == 0) errortime_read_data = $time;
                errors_read_data++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", errors_read_data, errortime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
