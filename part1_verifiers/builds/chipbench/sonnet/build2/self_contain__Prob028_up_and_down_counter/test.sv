// Testbench for the decimal up/down counter (async active-low reset, registered zero flag).
// Cycle layout (P = clk posedge, period 10): new inputs at P+3, compares at P+5, P+8 and P'+2.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, mode;
    wire [3:0] num_ref, num_dut;
    wire       zero_ref, zero_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, j, n, dens, v;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_dut), .zero(zero_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({num_ref, zero_ref} !== {num_dut, zero_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d rst_n=%b mode=%b ref number=%0d zero=%b  dut number=%0d zero=%b",
                             $time, tag, rst_n, mode, num_ref, zero_ref, num_dut, zero_dut);
            end
        end
    endtask

    // one clock cycle; entered at P+3, returns at P'+3
    task automatic step(input r, input m);
        begin
            rst_n = r; mode = m;
            #2 check(1);                    // P+5
            #3 check(2);                    // P+8
            @(posedge clk); #2 check(3);    // P'+2
            #1;
        end
    endtask

    task automatic run(input m, input integer cnt);
        integer q;
        begin for (q = 0; q < cnt; q = q + 1) step(1, m); end
    endtask

    task automatic glitch(input m);
        begin
            rst_n = 0; mode = m;
            #2 check(4);
            rst_n = 1;
            #3 check(5);
            @(posedge clk); #2 check(3);
            #1;
        end
    endtask

    initial begin
        rst_n = 1; mode = 0;
        #1 rst_n = 0;
        #1;                                 // t=2 (outputs are only compared from the first clock edge on)
        @(posedge clk); #2 check(3);
        #1;
        step(0, 1); step(0, 0); step(0, 1);
        // up: 3 full wraps; down: 3 full wraps
        run(1, 33);
        run(0, 33);
        // after a reset the first count in each direction
        step(0, 0); run(0, 12);                       // 0 -> 9 -> 8 ...
        step(0, 1); run(1, 12);
        // direction reversals at every value
        for (v = 0; v < 10; v = v + 1) begin
            step(0, 1); run(1, v);                    // number = v
            run(0, 1); run(1, 1); run(1, 1); run(0, 1); run(0, 1);
            run(0, 12);
        end
        // bouncing around 0 and 9
        for (i = 0; i < 30; i = i + 1) step(1, i[0]);
        for (i = 0; i < 30; i = i + 1) step(1, i[1]);
        for (i = 0; i < 30; i = i + 1) step(1, (i % 3) == 0);
        // resets (1..3 edges) from every value and both directions, then continue in both directions
        for (v = 0; v < 10; v = v + 1) begin
            for (j = 0; j < 2; j = j + 1) begin
                step(0, 0); run(1, v);
                n = 1 + ((v + j) % 3);
                repeat (n) step(0, $urandom);
                run(j, 13);
            end
        end
        // async glitches from every value (zero flag may be 1 at the glitch)
        for (v = 0; v < 12; v = v + 1) begin
            step(0, 1); run(1, v % 10);
            glitch($urandom);
            run(v[0], 12);
            run(1, v % 10);
            glitch($urandom);
            run(v[1], 4);
        end
        // random: several mode densities, random resets
        for (dens = 0; dens < 5; dens = dens + 1) begin
            for (i = 0; i < 1200; i = i + 1) begin
                case (dens)
                    0: step(1, $urandom);
                    1: step(1, ($urandom % 8) != 0);
                    2: step(1, ($urandom % 8) == 0);
                    3: step(1, ($urandom % 3) != 0);
                    default: step(1, i[3]);
                endcase
                if (($urandom % 70) == 0) begin
                    n = 1 + ($urandom % 3);
                    repeat (n) step(0, $urandom);
                end
                if (($urandom % 70) == 0) glitch($urandom);
            end
        end
        run(0, 20);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
