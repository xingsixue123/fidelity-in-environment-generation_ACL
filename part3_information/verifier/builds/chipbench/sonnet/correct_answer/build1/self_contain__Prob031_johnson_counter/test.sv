`timescale 1ns/1ps
// Testbench for the 4-bit Johnson counter with active-low ASYNCHRONOUS reset.
// Clock: period 20 (posedge at 10, 30, ...; negedge at 20, 40, ...). Inputs change at the negedge (N) or at
// well-defined off-edge times (P+3, P+6, N+8) so reset is asserted/released asynchronously between clock edges.
// Samples per cycle: N+2 (after input change), N+9 (just before posedge), P+1 (after the update), plus P+4/P+7
// after mid-cycle asynchronous reset events. Comparison starts after the first clock edge with rst_n=0.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg rst_n;
    wire [3:0] r_Q, d_Q;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .Q(r_Q));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .Q(d_Q));

    integer errors  = 0;
    integer samples = 0;
    reg armed = 1'b0;

    task automatic chk;
        begin
            if (armed) begin
                samples = samples + 1;
                if (r_Q !== d_Q) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b exp=%b got=%b", $time, rst_n, r_Q, d_Q);
                end
            end
        end
    endtask

    // One clock cycle, entered at a negedge right after the inputs were set.
    // mid: 0 none; 1 assert rst_n at P+3 (stays low); 2 assert at P+3, release at P+6 (pulse without clock edge);
    //      3 release at P+3; 5 release at N+8 (just before the edge); 6 assert at N+8 (just before the edge)
    task automatic cyc(input integer mid);
        begin
            #2 chk;
            if (mid == 5)      begin #6 rst_n = 1'b1; #1 chk; end
            else if (mid == 6) begin #6 rst_n = 1'b0; #1 chk; end
            else               begin #7 chk; end
            @(posedge clk);
            #1 chk;
            case (mid)
                1: begin #2 rst_n = 1'b0; #1 chk; end
                2: begin #2 rst_n = 1'b0; #1 chk; #2 rst_n = 1'b1; #1 chk; end
                3: begin #2 rst_n = 1'b1; #1 chk; end
                default: ;
            endcase
            @(negedge clk);
        end
    endtask

    task automatic run(input integer n, input integer rn);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) begin
                rst_n = rn[0];
                cyc(0);
            end
        end
    endtask

    integer i, j, s;
    integer seed = 32'h31313131;
    reg [31:0] r;

    initial begin
        rst_n = 1'b1;                // reset asserted from t=3
        #3 rst_n = 1'b0;                // real falling edge of rst_n before the first clock edge (t=10)
        @(posedge clk);
        #1 armed = 1'b1;
        @(negedge clk);
        // initial reset held for 3 cycles, then free run for 2.5 laps
        run(3, 0);
        run(20, 1);
        // reset (set at negedge) in every state s of the sequence; held 1 or 2 cycles
        for (s = 0; s < 8; s = s + 1) begin
            run(s + 1, 1);
            run(1 + (s % 2), 0);
            run(3, 1);
        end
        // asynchronous assert between clock edges (mid=1, stays low), checked immediately, in every state
        for (s = 0; s < 8; s = s + 1) begin
            run(s + 1, 1);
            rst_n = 1'b1; cyc(1);       // assert at P+3
            rst_n = 1'b0; cyc(0);       // still low over the next edge
            rst_n = 1'b0; cyc(3);       // release between edges (P+3)
            run(10, 1);
        end
        // pulse between clock edges without any edge during reset (async must still clear)
        for (s = 0; s < 8; s = s + 1) begin
            run(s + 2, 1);
            rst_n = 1'b1; cyc(2);
            run(3, 1);
        end
        // reset released / asserted just before the clock edge
        for (s = 0; s < 8; s = s + 1) begin
            run(s + 1, 1);
            rst_n = 1'b0; cyc(0);
            rst_n = 1'b0; cyc(5);       // release 2 units before the edge: the edge counts
            run(3, 1);
            rst_n = 1'b1; cyc(6);       // assert 2 units before the edge: edge must not count
            rst_n = 1'b0; cyc(0);
            run(2, 1);
        end
        // reset on consecutive cycles (alternating)
        for (i = 0; i < 20; i = i + 1) begin
            rst_n = 1'b0; cyc(0);
            rst_n = 1'b1; cyc(0);
        end
        // random
        for (i = 0; i < 6000; i = i + 1) begin
            r = $random(seed);
            rst_n = (r[3:0] != 4'd0);
            j = 0;
            if (r[9:8] == 2'd0) begin
                case (r[12:10])
                    3'd0: j = 1;
                    3'd1: j = 2;
                    3'd2: j = 3;
                    3'd3: j = 5;
                    3'd4: j = 6;
                    default: j = 0;
                endcase
            end
            cyc(j);
        end
        run(10, 1);
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
