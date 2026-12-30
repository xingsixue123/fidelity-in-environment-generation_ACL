`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
// All addresses applied are 0..7.  After every mid-run reset all 8 locations are rewritten before any read,
// and no write is applied while rst_n is low.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] read_data_ref, read_data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

    integer errors = 0, samples = 0, err_rd = 0;
    integer seed = 32'h00c0ffee;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(read_data_ref, read_data_dut, 4)) begin e = 1'b1; err_rd++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    task automatic idle_bus;
        read_en = 1'b0; write_en = 1'b0;
    endtask

    // write all eight locations (no reads)
    task automatic rewrite_all(input int variant);
        integer k, r;
        for (k = 0; k < 8; k++) begin
            r = $random(seed);
            read_en = 1'b0; write_en = 1'b1;
            write_addr = (variant == 0) ? k : (7 - k);
            write_data = r[3:0];
            if (variant == 2) write_data = k[3:0] ^ 4'hA;
            read_addr = r[10:8];
            cyc(1);
        end
        write_en = 1'b0;
    endtask

    // read all eight locations back to back
    task automatic read_all;
        integer k;
        for (k = 0; k < 8; k++) begin
            read_en = 1'b1; read_addr = k;
            cyc(1);
        end
        read_en = 1'b0;
        cyc(2);
    endtask

    task automatic traffic(input int n, input int p_rd, input int p_wr);
        integer k, r;
        for (k = 0; k < n; k++) begin
            r = $random(seed);
            read_en    = (r[7:0]   % 100) < p_rd;
            write_en   = (r[15:8]  % 100) < p_wr;
            write_addr = {5'b0, r[18:16]};
            write_data = r[23:20];
            // same-address read/write about half the time
            read_addr  = r[24] ? {5'b0, r[18:16]} : {5'b0, r[27:25]};
            cyc(1);
        end
        read_en = 1'b0; write_en = 1'b0;
    endtask

    integer i, r;
    initial begin
        read_en = 1'b0; write_en = 1'b0; read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        read_en = 1'b1; read_addr = 8'd3;   // reads attempted during reset must not leak
        cyc(3);
        rst_n = 1'b1;
        read_en = 1'b0;
        // start-up: every location reads 0 until first written
        read_all;
        read_en = 1'b1; read_addr = 8'd5; cyc(1); read_addr = 8'd0; cyc(1); read_addr = 8'd7; cyc(1); read_en = 1'b0; cyc(2);
        // directed write / read
        write_en = 1'b1; write_addr = 8'd2; write_data = 4'hA; cyc(1);
        write_en = 1'b0; cyc(1);
        read_en = 1'b1; read_addr = 8'd2; cyc(1);            // read A
        read_en = 1'b0; cyc(2);                                // holds
        write_en = 1'b1; write_addr = 8'd2; write_data = 4'h5; read_en = 1'b0; cyc(1);   // overwrite, no read: read_data must hold A
        write_en = 1'b0; cyc(2);
        // same-address read and write in the same cycle: old data (5) then new (C) next time
        write_en = 1'b1; write_addr = 8'd2; write_data = 4'hC; read_en = 1'b1; read_addr = 8'd2; cyc(1);
        write_en = 1'b0; read_en = 1'b1; cyc(1);
        read_en = 1'b0; cyc(2);
        // write with read_en low must not touch read_data; read of other address while writing
        write_en = 1'b1; write_addr = 8'd7; write_data = 4'h9; read_en = 1'b1; read_addr = 8'd2; cyc(1);
        write_en = 1'b0; read_addr = 8'd7; cyc(1);
        read_en = 1'b0; cyc(1);
        // write_en low: data bus changes must not write
        write_en = 1'b0; write_addr = 8'd4; write_data = 4'hF; cyc(2);
        read_en = 1'b1; read_addr = 8'd4; cyc(1); read_en = 1'b0; cyc(1);
        // fill all, read all
        rewrite_all(0);
        read_all;
        rewrite_all(1);
        read_all;
        // random traffic
        traffic(400, 60, 50);
        traffic(200, 90, 90);
        traffic(100, 20, 80);
        traffic(100, 80, 20);
        // asynchronous reset between edges: read_data clears at once, memory is rewritten afterwards
        read_en = 1'b1; read_addr = 8'd2; cyc(1);
        #3 rst_n = 1'b0; read_en = 1'b0; write_en = 1'b0;
        cyc(2);
        #2 rst_n = 1'b1;
        cyc(2);
        rewrite_all(2);
        read_all;
        traffic(300, 60, 50);
        // reset while reading (read_en high around the reset), several offsets
        read_en = 1'b1; read_addr = 8'd1; cyc(1);
        #3 rst_n = 1'b0;
        read_en = 1'b1; read_addr = 8'd6;
        cyc(1);
        #4 rst_n = 1'b1;
        read_en = 1'b0;
        cyc(1);
        rewrite_all(0);
        traffic(200, 70, 60);
        // short reset pulse between edges (read_data must clear and stay cleared until the next read)
        read_en = 1'b1; read_addr = 8'd7; cyc(1);
        read_en = 1'b0; cyc(1);
        #4 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        cyc(2);
        rewrite_all(1);
        read_all;
        // reset pulse covering one rising edge, with read_en high on that edge
        read_en = 1'b1; read_addr = 8'd3; cyc(1);
        #3 rst_n = 1'b0;
        cyc(1);
        #2 rst_n = 1'b1;
        read_en = 1'b0; cyc(1);
        rewrite_all(2);
        traffic(500, 60, 50);
        // random multi-reset section: reset (read_en may be high while in reset), rewrite all, random traffic
        for (i = 0; i < 12; i++) begin
            r = $random(seed);
            read_en = r[0]; write_en = 1'b0;
            #(2 + r[2:1]) rst_n = 1'b0;          // +3 .. +6 ns after a rising edge
            if (r[4]) cyc(1 + r[5]); else #2;    // either spans rising edges or is a pulse between two edges
            rst_n = 1'b1;
            read_en = 1'b0;                      // locations are not read again before being rewritten
            if (r[6]) cyc(1);
            rewrite_all(r[8:7] % 3);
            traffic(80, 50 + r[12:9], 50);
        end
        cyc(5);
        $finish;
    end

    final begin
        if (err_rd) $display("Hint: Output 'read_data' has %0d mismatching samples.", err_rd);
        else        $display("Hint: Output 'read_data' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
