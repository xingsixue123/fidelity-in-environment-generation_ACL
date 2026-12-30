module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic a,
    output logic match
);
    logic [7:0] a_tem;
    logic [7:0] prior_tem;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) a_tem <= 0;
        else a_tem <= {a_tem[6:0], a};
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin prior_tem <= 0; match <= 0; end
        else begin prior_tem <= a_tem; match <= (prior_tem == 8'b01110001); end
    end
endmodule
