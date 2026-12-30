// Testbench: min-of-three, 2-stage pipeline, async active-low reset.
// Timing per cycle (clk period 10, posedge P at 5,15,...): inputs change at P+3,
// compare at P+5, P+8 (before next edge) and P'+2 (after next edge).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    task check;
        begin
            samples = samples + 1;
            if (d_ref !== d_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d rst_n=%b a=%0d b=%0d c=%0d : ref d=%0d dut d=%b (%0d)",
                             $time, rst_n, a, b, c, d_ref, d_dut, d_dut);
            end
        end
    endtask

    // One clock cycle. Entered at P+3, returns at P'+3.
    task cyc(input r, input [7:0] ia, input [7:0] ib, input [7:0] ic);
        begin
            rst_n = r; a = ia; b = ib; c = ic;
            #2 check;          // P+5  (async reset effect must already be visible)
            #3 check;          // P+8
            @(posedge clk);
            #2 check;          // P'+2
            #1;
        end
    endtask

    // Reset pulse that does NOT span any clock edge (low from P+3 to P+5): async reset must still clear.
    task rst_pulse(input [7:0] ia, input [7:0] ib, input [7:0] ic);
        begin
            a = ia; b = ib; c = ic;
            rst_n = 0;
            #2 check;          // P+5
            rst_n = 1;
            #1 check;          // P+6
            #2 check;          // P+8
            @(posedge clk);
            #2 check;
            #1;
        end
    endtask

    function [7:0] rnd8(input integer mode);
        reg [31:0] r;
        begin
            r = $urandom;
            case (mode)
                0: rnd8 = r[7:0];
                1: rnd8 = {6'b0, r[1:0]};          // many ties
                2: rnd8 = {r[0], 7'b0} | {5'b0, r[3:1]};
                3: rnd8 = (r[2:0] == 0) ? 8'hFF : (r[2:0] == 1) ? 8'h00 : r[10:3];
                default: rnd8 = r[7:0];
            endcase
        end
    endfunction

    integer i, j, k, m, n;
    reg [7:0] corner [0:6];

    initial begin
        corner[0] = 8'h00; corner[1] = 8'h01; corner[2] = 8'h7F; corner[3] = 8'h80;
        corner[4] = 8'h81; corner[5] = 8'hFE; corner[6] = 8'hFF;

        rst_n = 1; a = 8'h5A; b = 8'h33; c = 8'hC3;
        #1 rst_n = 0;                    // t=1: falling edge
        @(posedge clk); #2 check; #1;    // t=8 = P+3, first edge seen in reset

        // reset held for a few cycles with non-trivial inputs
        for (i = 0; i < 3; i = i + 1) cyc(0, rnd8(0), rnd8(0), rnd8(0));
        // release mid cycle, directed latency probe (distinct, easily identifiable values)
        cyc(1, 8'd50, 8'd40, 8'd60);
        cyc(1, 8'd10, 8'd200, 8'd30);
        cyc(1, 8'd100, 8'd90, 8'd5);
        cyc(1, 8'd255, 8'd254, 8'd253);
        cyc(1, 8'd1, 8'd2, 8'd3);
        cyc(1, 8'd0, 8'd0, 8'd0);
        cyc(1, 8'd7, 8'd7, 8'd7);
        cyc(1, 8'd9, 8'd8, 8'd7);

        // every ordering / tie pattern of the corner values
        for (i = 0; i < 7; i = i + 1)
            for (j = 0; j < 7; j = j + 1)
                for (k = 0; k < 7; k = k + 1)
                    cyc(1, corner[i], corner[j], corner[k]);

        // each input being the unique minimum / maximum, with random other values
        for (i = 0; i < 300; i = i + 1) begin
            m = $urandom_range(0, 2);
            n = $urandom_range(0, 255);
            case (m)
                0: cyc(1, n[7:0], rnd8(0) | n[7:0], rnd8(0) | n[7:0]);
                1: cyc(1, rnd8(0) | n[7:0], n[7:0], rnd8(0) | n[7:0]);
                2: cyc(1, rnd8(0) | n[7:0], rnd8(0) | n[7:0], n[7:0]);
            endcase
        end

        // random stimulus, several distributions, with random resets (async: asserted/released away from edges)
        for (i = 0; i < 6000; i = i + 1) begin
            m = (i / 500) % 4;
            n = $urandom_range(0, 99);
            if (n < 2)       cyc(0, rnd8(m), rnd8(m), rnd8(m));          // reset one cycle (spans an edge)
            else if (n < 3) begin                                         // reset 2-3 cycles
                cyc(0, rnd8(m), rnd8(m), rnd8(m));
                cyc(0, rnd8(m), rnd8(m), rnd8(m));
                if ($urandom_range(0,1)) cyc(0, rnd8(m), rnd8(m), rnd8(m));
            end
            else if (n < 5)  rst_pulse(rnd8(m), rnd8(m), rnd8(m));       // short pulse between edges
            else             cyc(1, rnd8(m), rnd8(m), rnd8(m));
        end

        // reset pulses right after non-zero data has filled both stages
        for (i = 0; i < 40; i = i + 1) begin
            cyc(1, 8'd200 + i[3:0], 8'd180, 8'd250);
            cyc(1, 8'd201, 8'd181, 8'd251);
            cyc(1, 8'd202, 8'd182, 8'd252);
            rst_pulse(8'd203, 8'd183, 8'd253);
            cyc(1, 8'd204, 8'd184, 8'd254);
            cyc(1, 8'd205, 8'd185, 8'd255);
            cyc(1, 8'd206, 8'd186, 8'd250);
        end

        #1 $finish;
    end

    final begin
        $display("Hint: errors=%0d samples=%0d", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
