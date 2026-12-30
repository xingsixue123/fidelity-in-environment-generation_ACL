`timescale 1ns/1ps

module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    integer errors = 0, samples = 0, err_d = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(d_ref, d_dut, 8)) begin e = 1; err_d++; end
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
    integer seed, k, n;
    reg [7:0] corner [0:7];

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask
    task automatic newin;
        begin a = $random(seed); b = $random(seed); c = $random(seed); end
    endtask
    task automatic setin(input [7:0] x, input [7:0] y, input [7:0] z);
        begin a = x; b = y; c = z; end
    endtask

    initial begin
        seed = 32'h3a11;
        corner[0] = 8'h00; corner[1] = 8'h01; corner[2] = 8'h7F; corner[3] = 8'h80;
        corner[4] = 8'h81; corner[5] = 8'hFE; corner[6] = 8'hFF; corner[7] = 8'h55;
        rst_n = 1'b1; a = 8'd200; b = 8'd150; c = 8'd250;
        #2 rst_n = 1'b0;                 // asynchronous reset before the first edge, inputs non-zero
        cyc(3);                          // still low across edges 5,15,25
        rst_n = 1'b1;                    // released right after an edge
        // first two edges after release: d must still be 0 although inputs are non-zero
        setin(8'd30, 8'd40, 8'd50); cyc(1);
        setin(8'd90, 8'd10, 8'd70); cyc(1);
        setin(8'd5,  8'd6,  8'd7);  cyc(1);
        // directed: every position of the minimum, ties, 0 and 255 (unsigned compare)
        for (n = 0; n < 8; n = n + 1)
            for (k = 0; k < 27; k = k + 1) begin
                setin(corner[(n + (k % 3)) % 8], corner[(n + (k / 3 % 3) * 3 + 1) % 8], corner[(n + (k / 9) * 5 + 2) % 8]);
                cyc(1);
            end
        // hold inputs for a few cycles, then change
        repeat (20) begin newin; cyc(1 + ($random(seed) & 3)); end
        // random
        repeat (2000) begin newin; cyc(1); end
        // reset asserted between edges (at +3 ns) for less than a cycle, no edge inside the pulse
        newin; cyc(2);
        #3 rst_n = 1'b0; #2 rst_n = 1'b1;
        cyc(1); newin; cyc(1); newin; cyc(1); newin; cyc(3);
        // reset asserted between edges, held over two edges, released at +7 ns
        newin; cyc(1);
        #3 rst_n = 1'b0; cyc(1); newin; cyc(1); newin;
        #6 rst_n = 1'b1;
        cyc(1); newin; cyc(1); newin; cyc(1); newin; cyc(4);
        // reset held across exactly one edge, released just after it
        newin; cyc(2);
        #8 rst_n = 1'b0; cyc(1); rst_n = 1'b1; newin; cyc(1); newin; cyc(1); newin; cyc(3);
        // reset in the middle of random traffic, several times at different phases
        for (k = 0; k < 40; k = k + 1) begin
            repeat (3 + (k % 5)) begin newin; cyc(1); end
            #(1 + (k % 8)) rst_n = 1'b0;
            #(1 + ((k * 3) % 9)) rst_n = 1'b1;
            @(posedge clk); #1;
        end
        repeat (100) begin newin; cyc(1); end
        $finish;
    end

    final begin
        if (err_d) $display("Hint: Output 'd' has %0d mismatching samples.", err_d);
        else       $display("Hint: Output 'd' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
