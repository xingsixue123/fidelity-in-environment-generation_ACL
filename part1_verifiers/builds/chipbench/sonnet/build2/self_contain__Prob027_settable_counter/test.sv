// Testbench for the settable counter (async active-low reset, registered number/zero one cycle behind the internal count).
// Cycle layout (P = clk posedge, period 10): new inputs at P+3, compares at P+5, P+8 and P'+2.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg       rst_n, set;
    reg [3:0] set_num;
    wire       zero_ref, zero_dut;
    wire [3:0] num_ref,  num_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, j, n, v, dens;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(num_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(num_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({zero_ref, num_ref} !== {zero_dut, num_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d rst_n=%b set=%b set_num=%h ref zero=%b number=%h  dut zero=%b number=%h",
                             $time, tag, rst_n, set, set_num, zero_ref, num_ref, zero_dut, num_dut);
            end
        end
    endtask

    // one clock cycle; entered at P+3, returns at P'+3
    task automatic step(input r, input s, input [3:0] sn);
        begin
            rst_n = r; set = s; set_num = sn;
            #2 check(1);                    // P+5
            #3 check(2);                    // P+8
            @(posedge clk); #2 check(3);    // P'+2
            #1;
        end
    endtask

    task automatic run(input integer cnt);
        integer q;
        begin for (q = 0; q < cnt; q = q + 1) step(1, 0, $urandom); end
    endtask

    // reset pulse entirely between two edges
    task automatic glitch(input s, input [3:0] sn);
        begin
            rst_n = 0; set = s; set_num = sn;
            #2 check(4);
            rst_n = 1;
            #3 check(5);
            @(posedge clk); #2 check(3);
            #1;
        end
    endtask

    initial begin
        rst_n = 1; set = 0; set_num = 0;
        #1 rst_n = 0;
        #1;                                 // t=2 (outputs are only compared from the first clock edge on)
        @(posedge clk); #2 check(3);
        #1;
        step(0, 0, 4'h0); step(0, 1, 4'h9); step(0, 1, 4'h0); step(0, 0, 4'h5);   // set is ignored in reset
        // free run: 3 wraps
        run(52);
        // set every value, each followed by a free run through the wrap
        for (v = 0; v < 16; v = v + 1) begin
            step(1, 1, v[3:0]);
            run(18);
        end
        // set held several cycles with changing values
        step(1, 1, 4'h3); step(1, 1, 4'h4); step(1, 1, 4'h0); step(1, 1, 4'h0); step(1, 1, 4'hF); step(1, 1, 4'hF); run(5);
        // alternating set / no set
        for (i = 0; i < 40; i = i + 1) step(1, i[0], $urandom);
        run(5);
        // reset from every internal count value, held 1..3 edges, then immediate set / no set after release
        for (v = 0; v < 16; v = v + 1) begin
            step(1, 1, v[3:0]); step(1, 0, 0); step(1, 0, 0);
            n = 1 + (v % 3);
            for (j = 0; j < n; j = j + 1) step(0, v[0], $urandom);
            if (v % 2) step(1, 1, 4'h7); else step(1, 0, 0);
            run(3);
        end
        // async glitch resets with various counter states
        for (v = 0; v < 24; v = v + 1) begin
            step(1, 1, v[3:0]); run(v % 5);
            glitch(v[1], $urandom);
            run(4);
        end
        // random: several set densities
        for (dens = 0; dens < 5; dens = dens + 1) begin
            for (i = 0; i < 1200; i = i + 1) begin
                case (dens)
                    0: step(1, ($urandom % 2) == 0, $urandom);
                    1: step(1, ($urandom % 10) == 0, $urandom);
                    2: step(1, ($urandom % 3) != 0, $urandom);
                    3: step(1, ($urandom % 4) == 0, ($urandom % 2) ? 4'h0 : 4'hF);
                    default: step(1, ($urandom % 6) == 0, $urandom);
                endcase
                if (($urandom % 60) == 0) begin
                    n = 1 + ($urandom % 3);
                    for (j = 0; j < n; j = j + 1) step(0, $urandom, $urandom);
                end
                if (($urandom % 60) == 0) glitch($urandom, $urandom);
            end
        end
        run(20);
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
