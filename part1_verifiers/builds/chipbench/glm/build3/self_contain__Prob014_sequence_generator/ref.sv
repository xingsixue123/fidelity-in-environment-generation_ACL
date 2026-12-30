module RefModule (
    input wire clk,
    input logic rst_n,
    output logic data
);
    logic [5:0] seq;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) seq <= 6'b001011;
        else seq <= {seq[4:0], seq[5]};
    end
    assign data = seq[5];
endmodule

