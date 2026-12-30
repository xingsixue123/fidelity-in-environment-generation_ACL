module RefModule (
    input  clk,
    input  rst,     // active low
    input  data,
    output flag
);
    // S0: no prefix, S1: "1", S2: "10", S3: "101", ACC: "1011" (Moore accept state)
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;

    reg [2:0] st;
    reg       flag_r;

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st     <= S0;
            flag_r <= 1'b0;
        end else begin
            flag_r <= (st == ACC);   // registered: high the cycle after ACC is entered
            case (st)
                S0:  st <= data ? S1  : S0;
                S1:  st <= data ? S1  : S2;
                S2:  st <= data ? S3  : S0;
                S3:  st <= data ? ACC : S2;
                ACC: st <= data ? S1  : S2;
                default: st <= S0;
            endcase
        end
    end

    // The prompt does not say whether the reset is synchronous or asynchronous:
    // from the falling edge of rst until the first rising clock edge that samples
    // rst low, the output is a don't care (X).
    reg rst_clocked = 1'b0;
    always @(posedge clk or posedge rst)
        if (rst) rst_clocked <= 1'b0;
        else     rst_clocked <= 1'b1;

    assign flag = (!rst && !rst_clocked) ? 1'bx : flag_r;
endmodule
