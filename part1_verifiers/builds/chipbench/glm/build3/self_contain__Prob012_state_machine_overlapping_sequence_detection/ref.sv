module RefModule (
    input wire clk,
    input logic rst,
    output logic flag
);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4;
    logic [2:0] state;
    logic accept;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            accept <= 0;
            flag <= 0;
        end else begin
            case (state)
                S0: state <= 1'b1 ? S1 : S0;
                S1: state <= 1'b1 ? S1 : S2;
                S2: state <= 1'b1 ? S3 : S0;
                S3: state <= 1'b1 ? S4 : S2;
                S4: state <= 1'b1 ? S1 : S2;
            endcase
            accept <= (state == S3 && 1'b1);
            flag <= accept;
        end
    end
endmodule

