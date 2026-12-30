`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    reg  data;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors = 0, samples = 0, err_flag = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(flag_ref, flag_dut, 1)) begin e = 1'b1; err_flag++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- stimulus ----------------
    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // send n bits (MSB first) from v, one per clock cycle
    task automatic send(input logic [63:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) begin
            data = v[i];
            cyc(1);
        end
    endtask

    // asynchronous reset pulse starting 'off' ns after a rising edge (we are at +1 ns on entry), lasting 'w' ns;
    // afterwards realign to +1 ns after a rising edge.
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst = 1'b0;
        #(w) rst = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k, mode;
    initial begin
        rst = 1'b1; data = 1'b0;
        #2 rst = 1'b0;                 // asynchronous assertion before the first clock edge
        cyc(3);
        rst = 1'b1;                    // release just after a rising edge
        cyc(2);

        // directed patterns
        send(64'b0000, 4);
        send(64'b1011, 4);   send(64'b000, 3);            // single match
        send(64'b10110111, 8); send(64'b000, 3);          // two overlapping matches (from the spec)
        send(64'b1011011, 7);  send(64'b000, 3);          // overlap by one bit
        send(64'b1011011011, 10); send(64'b0, 2);         // chain of overlapping matches
        send(64'b10101011, 8); send(64'b0, 2);
        send(64'b1010, 4); send(64'b1011, 4); send(64'b0, 2);
        send(64'b111011, 6); send(64'b0, 2);
        send(64'b1101, 4); send(64'b1001, 4); send(64'b0111, 4); send(64'b0011, 4); send(64'b101, 3); send(64'b0, 1); send(64'b11, 2);
        send(64'b10111011, 8); send(64'b0, 3);            // 1011 followed by 1011 without overlap
        send(64'b10110, 5); send(64'b11, 2); send(64'b0, 2);

        // asynchronous reset while the accept state / flag are active
        send(64'b1011, 4);                // state = accept now (we are at +1 after the edge that entered accept)
        rst_pulse(3.0, 1.5);              // reset between edges while state = accept
        send(64'b1011, 4);
        cyc(1);                           // flag = 1 now (registered stage)
        rst_pulse(2.0, 3.0);              // reset between edges while flag = 1
        send(64'b0, 3);
        send(64'b101, 3);
        rst_pulse(6.0, 2.0);              // reset in second half of cycle with state = "101"
        send(64'b1, 1); send(64'b0, 3);   // after reset a lone "1" must not complete a pattern
        send(64'b1011, 4); send(64'b0, 3);

        // random with embedded patterns and occasional resets
        for (n = 0; n < 4000; n = n + 1) begin
            mode = $urandom_range(0, 15);
            if (mode == 0) begin
                send(64'b1011, 4);
            end else if (mode == 1) begin
                send(64'b1011011, 7);
            end else if (mode == 2) begin
                send(64'b101, 3);
                data = $urandom; cyc(1);
            end else if (mode == 3 && $urandom_range(0, 7) == 0) begin
                // random reset pulse at a random offset, random width (some spanning clock edges)
                k = $urandom_range(0, 3);
                if (k == 0)      rst_pulse(2.0 + $urandom_range(0, 6), 1.0 + $urandom_range(0, 3));
                else if (k == 1) rst_pulse(2.0 + $urandom_range(0, 6), 8.0 + $urandom_range(0, 12));
                else if (k == 2) begin rst = 1'b0; cyc(1 + $urandom_range(0, 2)); rst = 1'b1; end
                else             rst_pulse(1.0, 2.0);
            end else begin
                data = ($urandom_range(0, 99) < 55);
                cyc(1);
            end
        end
        // pure random stretch (50% ones)
        repeat (2000) begin data = $urandom; cyc(1); end
        send(64'b0, 4);
        $finish;
    end

    final begin
        if (err_flag) $display("Hint: Output 'flag' has %0d mismatching samples.", err_flag);
        else          $display("Hint: Output 'flag' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
