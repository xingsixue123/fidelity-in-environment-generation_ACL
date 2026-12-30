module RefModule (
    input wire clk,
    input logic rst_n,
    input logic a,
    output logic match
);
    logic [7:0] a_tem;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == 8'b01110001);
        end
    end
endmodule

