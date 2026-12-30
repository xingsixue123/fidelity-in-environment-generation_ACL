// Reference: OpenMIPS CP0 register file (synchronous reset, combinational read port).
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] REG_COUNT = 5'd9, REG_COMPARE = 5'd11, REG_STATUS = 5'd12,
                     REG_CAUSE = 5'd13, REG_EPC = 5'd14, REG_PRID = 5'd15, REG_CONFIG = 5'd16;

    wire [31:0] epc_val = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;

            if (we_i) begin
                case (waddr_i)
                    REG_COUNT:   count_o <= data_i;
                    REG_COMPARE: begin
                        compare_o   <= data_i;
                        timer_int_o <= 1'b0;
                    end
                    REG_STATUS:  status_o <= data_i;
                    REG_EPC:     epc_o <= data_i;
                    REG_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[23]  <= data_i[23];
                        cause_o[22]  <= data_i[22];
                    end
                    default: ;
                endcase
            end

            // exceptions / ERET (the exception update wins over a register write on shared bits)
            case (excepttype_i)
                32'h0000_0001: begin                       // interrupt: epc/BD always updated
                    epc_o         <= epc_val;
                    cause_o[31]   <= is_in_delayslot_i;
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd0;
                end
                32'h0000_0008, 32'h0000_000a, 32'h0000_000c, 32'h0000_000d: begin
                    if (!status_o[1]) begin                 // epc/BD only while EXL == 0
                        epc_o       <= epc_val;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1] <= 1'b1;
                    case (excepttype_i[3:0])
                        4'h8:    cause_o[6:2] <= 5'd8;
                        4'ha:    cause_o[6:2] <= 5'd10;
                        4'hc:    cause_o[6:2] <= 5'd12;
                        default: cause_o[6:2] <= 5'd13;
                    endcase
                end
                32'h0000_000e: status_o[1] <= 1'b0;         // ERET
                default: ;
            endcase
        end
    end

    // combinational read port: 0 during reset, 0 for addresses that are not implemented
    always @(*) begin
        if (rst) data_o = 32'd0;
        else begin
            case (raddr_i)
                REG_COUNT:   data_o = count_o;
                REG_COMPARE: data_o = compare_o;
                REG_STATUS:  data_o = status_o;
                REG_CAUSE:   data_o = cause_o;
                REG_EPC:     data_o = epc_o;
                REG_PRID:    data_o = prid_o;
                REG_CONFIG:  data_o = config_o;
                default:     data_o = 32'd0;
            endcase
        end
    end
endmodule
