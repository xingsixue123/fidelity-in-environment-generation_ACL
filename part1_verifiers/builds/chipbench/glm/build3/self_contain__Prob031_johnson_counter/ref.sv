module RefModule (
    input wire clk,
    input logic rst_n,
    output logic [3:0] Q
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) Q <= 0;
        else Q <= {~Q[0], Q[3:1]};
    end
endmodule

