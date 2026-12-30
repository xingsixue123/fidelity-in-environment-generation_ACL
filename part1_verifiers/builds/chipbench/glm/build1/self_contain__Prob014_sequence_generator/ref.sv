module RefModule(
    input  logic clk,
    input  logic rst_n,
    output logic data
);
    logic [5:0] rot, prior;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) rot <= 6'b001011; else rot <= {rot[4:0], rot[5]};
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) prior <= 0; else prior <= rot;
    end
    assign data = prior[5];
endmodule
