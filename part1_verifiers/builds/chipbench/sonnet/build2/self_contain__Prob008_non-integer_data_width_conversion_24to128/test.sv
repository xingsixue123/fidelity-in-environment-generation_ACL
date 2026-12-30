// Testbench: 24-bit -> 128-bit data width conversion, async active-low reset.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;                 // posedge at 5, 15, 25, ...

    reg        rst_n    = 1'b1;
    reg        valid_in = 1'b0;
    reg [23:0] data_in  = 24'd0;

    wire        vo_r, vo_d;
    wire [127:0] do_r, do_d;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(vo_r), .data_out(do_r));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(vo_d), .data_out(do_d));

    integer errors = 0, samples = 0, shown = 0;
    integer e_valid = 0, e_data = 0;

    task chk;
        begin
            samples = samples + 1;
            if ({vo_r, do_r} !== {vo_d, do_d}) begin
                errors = errors + 1;
                if (vo_r !== vo_d) e_valid = e_valid + 1;
                if (do_r !== do_d) e_data  = e_data + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst_n=%b vin=%b din=%h : ref(valid=%b data=%h) dut(valid=%b data=%h)",
                             $time, rst_n, valid_in, data_in, vo_r, do_r, vo_d, do_d);
                end
            end
        end
    endtask

    // One cycle. Entry/exit time is posedge+3.
    // rmode 0: plain; 1: short async reset pulse between edges; 2: assert reset (stays low); 3: release reset
    task cyc(input v, input [23:0] d, input integer rmode);
        begin
            valid_in = v; data_in = d;
            case (rmode)
                1: begin rst_n = 1'b0; #2 chk; #1 rst_n = 1'b1; #1 chk; #1 chk; end   // P+5, release P+6, P+7, P+8
                2: begin rst_n = 1'b0; #2 chk; #3 chk; end                              // P+5, P+8
                3: begin rst_n = 1'b1; #5 chk; end                                      // P+8
                default: begin #5 chk; end                                              // P+8
            endcase
            @(posedge clk); #2 chk; #1;
        end
    endtask

    task rst_hold(input integer k);
        integer i;
        begin
            cyc($urandom, $urandom, 2);
            for (i = 1; i < k; i = i + 1) cyc($urandom, $urandom, 0);
            cyc($urandom, $urandom, 3);
        end
    endtask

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
                end else if (vo_r === 1'b1 && r < prst + 120) begin
                    if ($urandom_range(0, 1)) cyc(($urandom_range(0, 99) < pv), $urandom, 1);
                    else rst_hold(1);
                end else
                    cyc(($urandom_range(0, 99) < pv), $urandom, 0);
            end
        end
    endtask

    integer k, j, m;
    initial begin
        // initial reset (async: falling edge at t=1, away from any clock edge)
        #1 rst_n = 1'b0;
        #2 chk;                              // t=3: outputs must already be 0
        @(posedge clk); #2 chk; #1;          // t=8 = posedge+3
        cyc(1, 24'hA5A5A5, 0); cyc(1, 24'h5A5A5A, 0); cyc(1, 24'hC3C3C3, 0);   // inputs during reset are ignored
        cyc(1, $urandom, 3);                 // release with valid_in high: first input of a 16-input cycle
        for (k = 0; k < 100; k = k + 1) cyc(1, $urandom, 0);                    // several full 16-input cycles, back to back
        for (k = 0; k < 40; k = k + 1) cyc(1, 24'hFFFFFF, 0);
        for (k = 0; k < 40; k = k + 1) cyc(1, 24'h000000, 0);
        for (k = 0; k < 40; k = k + 1) cyc(1, (k % 2) ? 24'hAAAAAA : 24'h555555, 0);
        for (k = 0; k < 48; k = k + 1) cyc(1, {k[7:0], ~k[7:0], k[7:0] ^ 8'h5A}, 0);
        // data present but valid low
        for (k = 0; k < 10; k = k + 1) cyc(0, 24'h3C3C3C, 0);
        // single inputs separated by idle cycles
        for (k = 0; k < 40; k = k + 1) begin cyc(1, $urandom, 0); cyc(0, 24'hEEEEEE, 0); cyc(0, 24'h111111, 0); end
        // gaps of every length at each position
        for (k = 0; k < 48; k = k + 1) begin
            cyc(1, $urandom, 0);
            for (j = 0; j < (k % 5); j = j + 1) cyc(0, $urandom, 0);
        end
        // reset (short pulse between edges) after k = 1..16 inputs; then 18 more inputs: count must restart at 0
        for (k = 1; k <= 16; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, $urandom, 0);
            cyc(0, 24'h000000, 1);
            for (j = 0; j < 18; j = j + 1) cyc(1, $urandom, 0);
            cyc(0, 24'h000000, 0); cyc(0, 24'h000000, 0);
        end
        // reset held over edges after k = 1..16 inputs, release with valid_in high
        for (k = 1; k <= 16; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, $urandom, 0);
            rst_hold(1 + (k % 3));
            for (j = 0; j < 17; j = j + 1) cyc(1, $urandom, 0);
            cyc(0, 24'h000000, 0);
        end
        // reset (pulse in a cycle presenting valid data) at each position
        for (k = 0; k < 16; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, $urandom, 0);
            cyc(1, $urandom, 1);
            for (j = 0; j < 17; j = j + 1) cyc(1, $urandom, 0);
        end
        // reset while valid_out is high (cycle after the 6th/11th/16th input)
        for (m = 0; m < 3; m = m + 1) begin
            for (k = 0; k < 4; k = k + 1) begin
                for (j = 0; j < (m == 0 ? 6 : (m == 1 ? 11 : 16)); j = j + 1) cyc(1, $urandom, 0);
                if (k % 2) cyc(0, 24'h000000, 1); else rst_hold(1 + k % 3);
                for (j = 0; j < 17; j = j + 1) cyc(1, $urandom, 0);
            end
        end
        // random phases
        rnd(3000, 100);
        rnd(3000, 70);
        rnd(3000, 30);
        rnd(1500, 10);
        rnd_rst(5000, 100, 6);
        rnd_rst(5000, 60, 10);
        rnd_rst(4000, 85, 25);
        rnd_rst(3000, 40, 15);
        rnd(300, 100);
        #1 $finish;
    end

    final begin
        $display("Hint: valid_out mismatches=%0d data_out mismatches=%0d", e_valid, e_data);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
