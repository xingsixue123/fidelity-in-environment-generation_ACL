// Testbench: data serial-to-parallel circuit (6 bits), async active-low reset.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;                 // posedge at 5, 15, 25, ...

    reg rst_n   = 1'b1;
    reg valid_a = 1'b0;
    reg data_a  = 1'b0;

    wire       ready_r, valid_r;
    wire [5:0] data_r;
    wire       ready_d, valid_d;
    wire [5:0] data_d;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_r), .valid_b(valid_r), .data_b(data_r));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_d), .valid_b(valid_d), .data_b(data_d));

    integer errors = 0, samples = 0, shown = 0;
    integer e_ready = 0, e_valid = 0, e_data = 0;

    task chk;
        begin
            samples = samples + 1;
            if ({ready_r, valid_r, data_r} !== {ready_d, valid_d, data_d}) begin
                errors = errors + 1;
                if (ready_r !== ready_d) e_ready = e_ready + 1;
                if (valid_r !== valid_d) e_valid = e_valid + 1;
                if (data_r  !== data_d)  e_data  = e_data + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst_n=%b va=%b da=%b : ref(ready=%b valid=%b data=%b) dut(ready=%b valid=%b data=%b)",
                             $time, rst_n, valid_a, data_a, ready_r, valid_r, data_r, ready_d, valid_d, data_d);
                end
            end
        end
    endtask

    // One cycle. Entry/exit time is posedge+3.
    // rmode 0: plain; 1: short async reset pulse between edges; 2: assert reset (stays low); 3: release reset
    task cyc(input v, input d, input integer rmode);
        begin
            valid_a = v; data_a = d;
            case (rmode)
                1: begin rst_n = 1'b0; #2 chk; #1 rst_n = 1'b1; #1 chk; #1 chk; end   // P+5, release P+6, P+7, P+8
                2: begin rst_n = 1'b0; #2 chk; #3 chk; end                              // P+5, P+8
                3: begin rst_n = 1'b1; #5 chk; end                                      // P+8
                default: begin #5 chk; end                                              // P+8
            endcase
            @(posedge clk); #2 chk; #1;
        end
    endtask

    // reset held for k edges (inputs keep toggling), then released
    task rst_hold(input integer k);
        integer i;
        begin
            cyc($urandom, $urandom, 2);
            for (i = 1; i < k; i = i + 1) cyc($urandom, $urandom, 0);
            cyc($urandom, $urandom, 3);
        end
    endtask

    // n cycles, valid_a high with probability pv/100, random data
    task rnd(input integer n, input integer pv);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(($urandom_range(0, 99) < pv), $urandom, 0);
        end
    endtask

    task rnd_rst(input integer n, input integer pv, input integer prst);
        integer i, r;
        begin
            for (i = 0; i < n; i = i + 1) begin
                r = $urandom_range(0, 999);
                if (r < prst) begin
                    case ($urandom_range(0, 3))
                        0, 1: cyc(($urandom_range(0, 99) < pv), $urandom, 1);
                        2:    rst_hold(1);
                        3:    rst_hold($urandom_range(2, 4));
                    endcase
                end else if (valid_r === 1'b1 && r < prst + 120) begin
                    // reset while valid_b is high
                    if ($urandom_range(0, 1)) cyc(($urandom_range(0, 99) < pv), $urandom, 1);
                    else rst_hold(1);
                end else
                    cyc(($urandom_range(0, 99) < pv), $urandom, 0);
            end
        end
    endtask

    integer k, j;
    initial begin
        // initial reset (async: falling edge at t=1, away from any clock edge)
        #1 rst_n = 1'b0;
        #2 chk;                              // t=3: outputs must already be 0 (async reset)
        @(posedge clk); #2 chk; #1;          // t=8 = posedge+3
        cyc(1, 1, 0); cyc(1, 0, 0);          // inputs presented during reset are ignored
        // release with valid_a held high: the first edge after release has ready_a=0 -> bit not received
        cyc(1, 1, 3);
        for (k = 0; k < 40; k = k + 1) cyc(1, (k % 3) == 0, 0);
        // pattern words, back to back
        for (k = 0; k < 36; k = k + 1) cyc(1, (k % 6) == 0 || (k % 6) == 5, 0);
        for (k = 0; k < 24; k = k + 1) cyc(1, 1, 0);
        for (k = 0; k < 24; k = k + 1) cyc(1, 0, 0);
        // data present but valid low: nothing received
        for (k = 0; k < 20; k = k + 1) cyc(0, 1, 0);
        // single bits separated by gaps
        for (k = 0; k < 14; k = k + 1) begin cyc(1, k[0], 0); cyc(0, 1, 0); cyc(0, 0, 0); end
        // partial word (k bits) then reset (short async pulse), then a full word
        for (k = 1; k <= 5; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, 1, 0);
            cyc(0, 0, 1);                                  // async pulse between edges
            for (j = 0; j < 8; j = j + 1) cyc(1, (j == 2) || (j == 7), 0);
            cyc(0, 0, 0); cyc(0, 0, 0);
        end
        // partial word then reset held over edges; resume right away (valid held high through release)
        for (k = 1; k <= 5; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, 1, 0);
            rst_hold(k);
            for (j = 0; j < 9; j = j + 1) cyc(1, (j == 3), 0);
            cyc(0, 0, 0);
        end
        // reset exactly when valid_b is high (the cycle after the sixth bit)
        for (k = 0; k < 6; k = k + 1) begin
            for (j = 0; j < 6; j = j + 1) cyc(1, 1, 0);
            if (k % 2) cyc(0, 0, 1); else rst_hold(1 + k % 3);
            for (j = 0; j < 7; j = j + 1) cyc(1, 1, 0);
        end
        // random phases
        rnd(1500, 100);
        rnd(1500, 70);
        rnd(1500, 30);
        rnd(800, 10);
        rnd_rst(4000, 100, 6);
        rnd_rst(4000, 60, 10);
        rnd_rst(4000, 85, 25);
        rnd_rst(3000, 40, 15);
        rnd(300, 100);
        #1 $finish;
    end

    final begin
        $display("Hint: ready_a mismatches=%0d valid_b mismatches=%0d data_b mismatches=%0d", e_ready, e_valid, e_data);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
