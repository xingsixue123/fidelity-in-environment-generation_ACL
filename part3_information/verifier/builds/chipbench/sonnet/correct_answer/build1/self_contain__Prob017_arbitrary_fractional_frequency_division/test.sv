`timescale 1ns/1ps
module tb;
    reg  clk_in = 1'b0;
    reg  rst    = 1'b0;
    wire clk_out_ref, clk_out_dut;

    RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
    TopModule dut_i (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));

    // period 20: posedge at 10,30,...; negedge 20,40,...
    always #10 clk_in = ~clk_in;

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0017;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if (clk_out_dut !== clk_out_ref) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b clk_out dut=%b ref=%b", $time, rst, clk_out_dut, clk_out_ref);
                end
            end
        end
    endtask

    // sample at +1,+4,+8,+9,+11,+14,+18,+19 after every rising edge (stimulus only changes at +3,+7,+13,+17)
    always @(posedge clk_in) begin
        #1 chk; #3 chk; #4 chk; #1 chk; #2 chk; #3 chk; #4 chk; #1 chk;
    end

    function integer rnd(input integer n);
        reg [31:0] r;
        begin
            r = $random(seed);
            rnd = r % n;
        end
    endfunction

    function integer offs(input integer k);
        begin
            case (k % 4) 0: offs = 3; 1: offs = 7; 2: offs = 13; default: offs = 17; endcase
        end
    endfunction

    // one clock period starting at a posedge; rst gets value rv at offset roff (0 = unchanged)
    task cyc(input rv, input integer roff);
        begin
            if (roff != 0) begin #(roff); rst = rv; end
            @(posedge clk_in);
        end
    endtask

    // rst low pulse between two edges: low at +a, high at +b  (rst must be 1 before)
    task rpulse(input integer a, input integer b);
        begin
            #(a); rst = 1'b0; #(b - a); rst = 1'b1;
            @(posedge clk_in);
        end
    endtask

    // assert at offset aoff, hold for len edges, release at offset roff of a later cycle
    task rst_event(input integer len, input integer aoff, input integer roff);
        integer n;
        begin
            cyc(1'b0, aoff);
            for (n = 1; n < len; n = n + 1) cyc(1'b0, 0);
            cyc(1'b1, roff);
        end
    endtask

    integer p, q, r;

    initial begin
        @(posedge clk_in);
        cmp_en = 1'b1;
        cyc(1'b0, 0);
        cyc(1'b0, 0);
        cyc(1'b1, 13);            // release between edges
        repeat (400) cyc(1'b1, 0); // several full 87-cycle patterns

        // reset at every phase of the pattern (and beyond), several offsets / lengths
        for (p = 1; p <= 190; p = p + 1) begin
            repeat (p) cyc(1'b1, 0);
            case (p % 6)
                0: rst_event(1, 3, 13);
                1: rst_event(1, 7, 17);
                2: rst_event(2, 13, 3);
                3: rst_event(1, 17, 7);
                4: rst_event(3, 3, 17);
                default: rst_event(1, 13, 13);
            endcase
        end
        repeat (200) cyc(1'b1, 0);

        // reset pulses that contain no clock edge (asynchronous behaviour)
        for (p = 1; p <= 120; p = p + 1) begin
            repeat (p % 17 + 1) cyc(1'b1, 0);
            case (p % 6)
                0: rpulse(3, 7);
                1: rpulse(3, 13);
                2: rpulse(3, 17);
                3: rpulse(7, 13);
                4: rpulse(7, 17);
                default: rpulse(13, 17);
            endcase
            repeat (p % 11 + 1) cyc(1'b1, 0);
        end

        // long reset with many clock edges
        rst_event(30, 3, 13);
        repeat (100) cyc(1'b1, 0);
        rst_event(5, 17, 7);
        repeat (100) cyc(1'b1, 0);

        // random
        repeat (6000) begin
            r = rnd(100);
            if (r < 3)       rst_event(1 + rnd(3), offs(rnd(4)), offs(rnd(4)));
            else if (r < 5)  begin q = rnd(6); case (q) 0: rpulse(3,7); 1: rpulse(3,13); 2: rpulse(3,17); 3: rpulse(7,13); 4: rpulse(7,17); default: rpulse(13,17); endcase end
            else if (r < 6)  rst_event(4 + rnd(8), offs(rnd(4)), offs(rnd(4)));
            else             cyc(1'b1, 0);
        end
        repeat (100) cyc(1'b1, 0);
        #25;
        $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
