module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, ...

    reg rst, d1, d2, sel;
    wire o1r, o2r, o3r, o1d, o2d, o3d;

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1r), .out2(o2r), .out3(o3r));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1d), .out2(o2d), .out3(o3d));

    integer errors = 0, samples = 0, shown = 0;

    task automatic cmp;
        begin
            samples = samples + 1;
            if ({o1r, o2r, o3r} !== {o1d, o2d, o3d}) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b : ref out1/2/3=%b%b%b dut=%b%b%b",
                             $time, rst, d1, d2, sel, o1r, o2r, o3r, o1d, o2d, o3d);
                end
            end
        end
    endtask

    // one clock cycle, called at P+3.
    //  P+3: apply d1,d2,sel and reset level rs        samples at P+4
    //  P+6: apply reset level rm and sel level sm      samples at P+7, P+8
    //  next edge, sample at P+2
    task automatic cyc(input a1, input a2, input s, input rs, input rm, input sm);
        begin
            d1 = a1; d2 = a2; sel = s; rst = rs;
            #2; cmp;                 // P+5 (>= 2 units after the reset event: tolerates `<= #1` register delays)
            #1; rst = rm; sel = sm;          // P+6
            #2; cmp;                 // P+8
            @(posedge clk); #2;
            cmp;                     // P+2
            #1;                      // P+3
        end
    endtask

    // plain cycle: reset inactive, sel constant
    task automatic pc(input a1, input a2, input s);
        begin cyc(a1, a2, s, 1'b1, 1'b1, s); end
    endtask

    integer i, k, n;
    reg [31:0] r;
    initial begin
        rst = 1; d1 = 0; d2 = 0; sel = 0;
        #1 rst = 0;                   // real falling edge: asynchronous reset
        #2; cmp;                      // t=3: outputs 0 "at once"
        @(posedge clk); #2; cmp;
        #1;
        cyc(1, 0, 0, 0, 0, 0);        // coins while in reset are ignored
        cyc(0, 1, 1, 0, 0, 1);
        cyc(1, 1, 0, 0, 1, 0);        // reset released mid-cycle (outputs stay 0, nothing was counted)

        // beverage 1 (sel=0), exact amounts
        pc(1,0,0); pc(1,0,0); pc(1,0,0); pc(0,0,0); pc(0,0,0);          // 0.5+0.5+0.5 = 1.5 -> out1, no change; amount cleared
        pc(0,1,0); pc(1,0,0); pc(0,0,0); pc(0,0,0);                     // 1 + 0.5
        pc(1,0,0); pc(0,1,0); pc(0,0,0); pc(0,0,0);                     // 0.5 + 1
        pc(0,1,0); pc(0,1,0); pc(0,0,0); pc(0,0,0); pc(0,0,0);          // 2 -> out1 + out3
        pc(0,1,0); pc(0,1,0); pc(1,0,0); pc(1,1,0); pc(0,0,0);          // coins presented in the serving cycle are not counted
        // beverage 2 (sel=1)
        pc(0,1,1); pc(0,1,1); pc(1,0,1); pc(0,0,1); pc(0,0,1);          // 2.5 -> out2 only
        pc(0,1,1); pc(0,1,1); pc(0,1,1); pc(0,0,1); pc(0,0,1);          // 3.0 -> out2 + out3
        pc(1,0,1); pc(1,0,1); pc(1,0,1); pc(1,0,1); pc(1,0,1); pc(1,0,1); pc(1,0,1);
        // sel switching while money is inserted
        pc(0,1,1); pc(1,0,1); pc(0,0,0); pc(0,0,0); pc(0,0,1);          // 1.5 held: sel=1 -> nothing, sel=0 -> serve
        pc(0,1,1); pc(0,1,1); pc(0,0,1); pc(0,0,0); pc(0,0,1); pc(0,0,1); // 2.0: sel0 would serve + change
        // both coins at once: only d1 counts
        pc(1,1,0); pc(1,1,0); pc(1,1,0); pc(0,0,0); pc(0,0,0);
        // sel toggles within a cycle (output follows sel combinationally); decision uses sel at the edge
        cyc(0,1,0, 1,1,1); cyc(0,1,1, 1,1,0); cyc(0,1,0, 1,1,1); cyc(0,0,0, 1,1,0); cyc(0,0,1, 1,1,1); cyc(0,0,1, 1,1,0);

        // asynchronous reset in the middle of a cycle while outputs are active
        pc(0,1,0); pc(0,1,0); cyc(0,0,0, 0,1,0); pc(0,0,0); pc(0,0,0);                    // glitch: reset pulse inside a cycle clears amount (no edge)
        pc(0,1,1); pc(0,1,1); pc(1,0,1); cyc(0,0,1, 1,0,1); pc(0,0,1); pc(0,0,1);         // asserted at P+6 while out2 is 1, held to the next edge
        pc(0,1,0); pc(0,1,0); cyc(0,0,0, 0,0,0); cyc(1,0,0, 0,1,0); pc(0,0,0); pc(0,0,0);

        // random: coin density and sel stability vary by phase
        for (i = 0; i < 40000; i = i + 1) begin
            r = $urandom;
            k = (i / 4000) % 5;
            case (k)
                0: begin d1 = (r[1:0] == 0); d2 = (r[3:2] == 0); end
                1: begin d1 = r[1]; d2 = r[2]; end
                2: begin d1 = (r[2:0] == 0); d2 = (r[5:3] == 0); end
                3: begin d1 = 0; d2 = r[0]; end
                4: begin d1 = r[0]; d2 = 0; end
            endcase
            // sel: sticky or toggling depending on phase
            if (r[9:6] == 0 || (k == 2 && r[8:6] == 0) || (k == 1)) n = r[10]; else n = sel;
            if (r[15:11] == 0) cyc(d1, d2, n, 1'b0, 1'b1, n);               // glitch reset pulse inside the cycle
            else if (r[15:11] == 1) begin cyc(d1, d2, n, 1'b0, 1'b0, n); cyc(d1, d2, n, 1'b0, 1'b1, n); end
            else if (r[15:11] == 2) cyc(d1, d2, n, 1'b1, 1'b0, n);          // reset asserted late (P+6), held across the edge
            else if (r[19:16] == 0) cyc(d1, d2, n, 1'b1, 1'b1, ~n);         // sel changes mid-cycle
            else cyc(d1, d2, n, 1'b1, 1'b1, n);
        end
        pc(0,0,0); pc(0,0,0);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
