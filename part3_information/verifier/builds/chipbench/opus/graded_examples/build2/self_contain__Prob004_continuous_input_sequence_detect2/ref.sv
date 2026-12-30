module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    // S0: nothing, S1: "0", S2: "01", S3: "011", S4: accept ("0110")
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            st <= S0;
        else if (st == S4) begin
            // accept state lasts one cycle; detections do not overlap;
            // an invalid cycle here restarts detection from scratch
            if (data_valid && !data) st <= S1;
            else                     st <= S0;
        end else if (data_valid) begin
            case (st)
                S0: st <= data ? S0 : S1;
                S1: st <= data ? S2 : S1;
                S2: st <= data ? S3 : S1;
                S3: st <= data ? S0 : S4;
                default: st <= S0;
            endcase
        end
    end

    assign match = rst_n & (st == S4);   // Moore output, 0 while reset is active
endmodule
