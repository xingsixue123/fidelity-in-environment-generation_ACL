module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
);
    localparam [2:0] S0  = 3'd0,   // nothing matched
                     S1  = 3'd1,   // "0"
                     S2  = 3'd2,   // "01"
                     S3  = 3'd3,   // "011"
                     ACC = 3'd4;   // "0110" accepted

    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            st <= S0;
        else if (st == ACC)
            // non-overlapping; an invalid cycle here restarts from scratch
            st <= (data_valid && !data) ? S1 : S0;
        else if (data_valid) begin
            case (st)
                S0:      st <= data ? S0 : S1;
                S1:      st <= data ? S2 : S1;
                S2:      st <= data ? S3 : S1;
                S3:      st <= data ? S0 : ACC;
                default: st <= S0;
            endcase
        end
        // invalid data: state unchanged
    end

    // Moore output, forced low while rst_n is low
    assign match = rst_n & (st == ACC);
endmodule
