// Testbench for self_contain__Prob005_signal_generator
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 5;
    wire [W-1:0] rv = {wave_ref};
    wire [W-1:0] dv = {wave_dut};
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

    task automatic sel(input [1:0] c, input integer cycles);
        begin
            wave_choice = c;
            repeat (cycles) tick;
        end
    endtask

    initial begin

        rst_n = 1'b1; wave_choice = 2'd0;
        #10 rst_n = 1'b0;
        tick; tick;
        rr;
        // square straight after reset release
        sel(0, 45);
        sel(1, 33);                    // sawtooth continues from the square's value
        sel(0, 25);                    // square selected while wave is somewhere in the sawtooth range
        sel(2, 100);                   // triangle: counts down first
        sel(1, 30);
        sel(2, 5);
        sel(1, 3);                     // triangle -> saw -> triangle with short saw
        sel(2, 60);
        sel(0, 12);
        sel(2, 5);
        sel(0, 10);
        sel(1, 1);
        sel(0, 25);
        sel(1, 1);
        sel(0, 9);
        sel(1, 1);
        sel(0, 11);
        sel(1, 60);
        sel(0, 50);
        sel(2, 50);
        // reset behaviour for each waveform
        for (i = 0; i < 3; i = i + 1) begin
            sel(i, 7 + 5 * i);
            ra; tick; tick; rr;        // held reset over clock edges, released mid-cycle
            sel(i, 50);
            sel(i, 3);
            rglitch;                   // async reset pulse between clock edges
            sel(i, 50);
        end
        // triangle from reset (wave = 0): counts up immediately
        ra; tick; rr;
        sel(2, 90);
        ra; tick; rr;
        sel(1, 5);
        sel(2, 30);
        // random segments
        for (n = 0; n < 700; n = n + 1) begin
            r = $urandom_range(0, 15);
            case (r)
                0: begin sel($urandom_range(0, 2), 1); end
                1: begin sel($urandom_range(0, 2), 2); end
                2: begin sel($urandom_range(0, 2), $urandom_range(3, 12)); end
                3: begin ra; repeat ($urandom_range(1, 2)) tick; rr; sel($urandom_range(0, 2), $urandom_range(1, 40)); end
                4: begin rglitch; sel($urandom_range(0, 2), $urandom_range(1, 40)); end
                default: begin sel($urandom_range(0, 2), $urandom_range(1, 45)); end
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
