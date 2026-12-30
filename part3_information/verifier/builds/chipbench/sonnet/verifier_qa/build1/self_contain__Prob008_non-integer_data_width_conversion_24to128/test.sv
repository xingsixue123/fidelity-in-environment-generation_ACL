// Testbench for self_contain__Prob008_non-integer_data_width_conversion_24to128
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  valid_in;
    reg  [23:0] data_in;
    wire valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref, data_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 129;
    wire [W-1:0] rv = {valid_out_ref, data_out_ref};
    wire [W-1:0] dv = {valid_out_dut, data_out_dut};
    integer errors  = 0;
    integer samples = 0;

    // bit i is checked when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ref=%h dut=%h", $time, rv, dv);
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): posedge+20, negedge+20, next posedge-10.
    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus helpers (inputs change 10 after posedge) ----------------
    task automatic tick;                 // advance to the next posedge + 10
        begin
            @(posedge clk);
            #10;
        end
    endtask
    task automatic ra;                   // call at posedge+10: assert reset asynchronously at posedge+40
        begin #30; rst_n = 1'b0; end
    endtask
    task automatic rr;                   // call at posedge+10: release reset at posedge+40
        begin #30; rst_n = 1'b1; end
    endtask
    task automatic rglitch;              // call at posedge+10: reset low from posedge+40 to posedge+80 (no clock edge inside)
        begin #30; rst_n = 1'b0; #40; rst_n = 1'b1; end
    endtask

    integer i, j, k, n, r;
    reg [127:0] tmp;

    task automatic cyc(input v);
        begin
            valid_in = v;
            data_in = {$urandom} ;
            if ($urandom_range(0, 9) == 0) data_in = 24'hFFFFFF;
            if ($urandom_range(0, 9) == 0) data_in = 24'h000000;
            tick;
        end
    endtask
    task automatic phase(input integer cycles, input integer pv);
        integer q;
        begin
            for (q = 0; q < cycles; q = q + 1) cyc($urandom_range(0, 99) < pv);
        end
    endtask

    initial begin

        rst_n = 1'b1; valid_in = 1'b0; data_in = 24'h0;
        #10 rst_n = 1'b0;
        tick; tick;
        valid_in = 1'b1; data_in = 24'hABCDEF;       // valid input during reset is ignored
        tick;
        rr;
        // continuous valid input: 3 full 16-word periods
        phase(100, 100);
        // distinct recognisable data: counter-patterned words
        for (i = 0; i < 48; i = i + 1) begin valid_in = 1'b1; data_in = {8'(i+1), 8'(~i), 8'(i * 7 + 3)}; tick; end
        // sparse input
        phase(120, 50);
        phase(80, 20);
        phase(80, 80);
        // reset in the middle of a group: counter and accumulated bits cleared (held / glitch)
        phase(8, 100);
        ra; tick; rr;
        phase(40, 100);
        phase(3, 100);
        rglitch;
        phase(40, 100);
        // reset exactly when valid_out is high
        phase(40, 100);
        i = 0;
        while (i < 3) begin
            phase(6, 100);                 // the 6th valid input ends this -> valid_out high now (counter dependent)
            rglitch;
            i = i + 1;
        end
        phase(35, 100);
        ra; tick; rr;
        phase(35, 100);
        // random traffic with resets
        for (n = 0; n < 260; n = n + 1) begin
            case ($urandom_range(0, 5))
                0: phase($urandom_range(5, 40), 100);
                1: phase($urandom_range(5, 40), 60);
                2: phase($urandom_range(5, 40), 30);
                3: begin
                    phase($urandom_range(1, 20), 80);
                    valid_in = $urandom; data_in = $urandom;
                    if ($urandom_range(0, 1)) begin ra; repeat ($urandom_range(0, 2)) tick; rr; end
                    else rglitch;
                end
                default: phase($urandom_range(1, 12), $urandom_range(0, 100));
            endcase
        end

        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
